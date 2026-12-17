"""КиноСписок — веб-приложение для ведения списка фильмов к просмотру.

Серверная часть на Flask: отдаёт две HTML-страницы (вход и главная)
и REST API (эндпоинты /api/...), через который клиентская часть работает с базой данных.
"""

import os
import threading
import webbrowser
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import database
from database import get_db

BASE_DIR = Path(__file__).resolve().parent

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "kinospisok-secret-key")
app.config["DATABASE"] = str(BASE_DIR / "kinospisok.db")
app.json.ensure_ascii = False          # русские буквы в ответах без \u-кодов
app.teardown_appcontext(database.close_db)

STATUSES = ("planned", "watched")
SORTS = {
    "added": "m.added_at DESC, m.id DESC",       # сначала новые
    "title": "lower_ru(m.title)",                # по названию
    "year": "m.year DESC",                       # сначала новые фильмы
    "rating": "m.rating DESC",                   # сначала с высокой оценкой
    "priority": "m.priority, m.added_at DESC",   # сначала важные
}
MOVIE_SELECT = """
    SELECT m.id, m.title, m.year, m.genre_id, g.name AS genre, m.director, m.priority,
           m.status, m.rating, m.note, m.added_at, m.watched_at
    FROM movies m
    LEFT JOIN genres g ON g.id = m.genre_id
"""


# ---------------------------------------------------------------- вспомогательные функции

def error(message, code):
    return jsonify({"error": message}), code


def login_required(view):
    """Эндпоинт доступен только после входа в систему."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return error("Нужно войти в систему", 401)
        return view(*args, **kwargs)
    return wrapper


def find_movie(movie_id):
    """Фильм текущего пользователя по id (чужие фильмы не находятся)."""
    row = get_db().execute(MOVIE_SELECT + " WHERE m.id = ? AND m.user_id = ?",
                           (movie_id, session["user_id"])).fetchone()
    return dict(row) if row else None


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def validate_movie(data, old=None):
    """Проверка данных фильма из формы. Возвращает (данные, None) или (None, текст ошибки)."""
    title = str(data.get("title") or "").strip()
    if not title:
        return None, "Введите название фильма"
    if len(title) > 200:
        return None, "Название не должно быть длиннее 200 символов"

    year = data.get("year")
    if year in (None, ""):
        year = None
    else:
        year = to_int(year)
        max_year = date.today().year + 5
        if year is None or not 1895 <= year <= max_year:
            return None, f"Год выпуска должен быть числом от 1895 до {max_year}"

    genre_id = data.get("genre_id")
    if genre_id in (None, ""):
        genre_id = None
    else:
        genre_id = to_int(genre_id)
        if genre_id is None or not get_db().execute("SELECT 1 FROM genres WHERE id = ?", (genre_id,)).fetchone():
            return None, "Такого жанра нет в справочнике"

    priority = to_int(data.get("priority", 2))
    if priority not in (1, 2, 3):
        return None, "Приоритет должен быть 1 (высокий), 2 (средний) или 3 (низкий)"

    status = data.get("status", old["status"] if old else "planned")
    if status not in STATUSES:
        return None, "Неизвестный статус фильма"

    rating = data.get("rating")
    if rating in (None, "") or status == "planned":
        rating = None
    else:
        rating = to_int(rating)
        if rating is None or not 1 <= rating <= 10:
            return None, "Оценка должна быть числом от 1 до 10"

    director = str(data.get("director") or "").strip() or None
    note = str(data.get("note") or "").strip() or None
    if director and len(director) > 100:
        return None, "Имя режиссёра не должно быть длиннее 100 символов"
    if note and len(note) > 500:
        return None, "Заметка не должна быть длиннее 500 символов"

    return {"title": title, "year": year, "genre_id": genre_id, "director": director,
            "priority": priority, "status": status, "rating": rating, "note": note}, None


def is_duplicate(movie, exclude_id=None):
    """Есть ли уже в списке пользователя фильм с таким же названием и годом."""
    # "year IS ?" вместо "year = ?": так совпадают и фильмы без года
    # (сравнение NULL = NULL в SQL не бывает истинным)
    row = get_db().execute(
        "SELECT id FROM movies WHERE user_id = ? AND lower_ru(title) = ?"
        " AND year IS ? AND id != ?",
        (session["user_id"], movie["title"].lower(), movie["year"],
         exclude_id or 0),
    ).fetchone()
    return row is not None


# ---------------------------------------------------------------- страницы

@app.route("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login_page"))
    return render_template("index.html")


@app.route("/login")
def login_page():
    if "user_id" in session:
        return redirect(url_for("index"))
    return render_template("login.html")


# ---------------------------------------------------------------- пользователи

@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    login = str(data.get("login") or "").strip()
    password = str(data.get("password") or "")
    if not 3 <= len(login) <= 30:
        return error("Логин должен содержать от 3 до 30 символов", 400)
    if len(password) < 6:
        return error("Пароль должен быть не короче 6 символов", 400)
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE login = ?", (login,)).fetchone():
        return error("Пользователь с таким логином уже зарегистрирован", 409)
    cur = db.execute("INSERT INTO users (login, password_hash) VALUES (?, ?)",
                     (login, generate_password_hash(password)))
    db.commit()
    session.clear()
    session["user_id"] = cur.lastrowid
    session["login"] = login
    return jsonify({"id": cur.lastrowid, "login": login}), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    login = str(data.get("login") or "").strip()
    password = str(data.get("password") or "")
    user = get_db().execute("SELECT * FROM users WHERE login = ?",
                            (login,)).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return error("Неверный логин или пароль", 401)
    session.clear()
    session["user_id"] = user["id"]
    session["login"] = user["login"]
    return jsonify({"id": user["id"], "login": user["login"]})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Вы вышли из системы"})


@app.get("/api/me")
@login_required
def me():
    return jsonify({"id": session["user_id"], "login": session["login"]})


# ---------------------------------------------------------------- справочник жанров

@app.get("/api/genres")
@login_required
def genres():
    rows = get_db().execute("SELECT id, name FROM genres ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])


# ---------------------------------------------------------------- фильмы (CRUD)

@app.get("/api/movies")
@login_required
def list_movies():
    """Список фильмов с фильтрами: status, genre_id, q (поиск по названию), sort."""
    sql = MOVIE_SELECT + " WHERE m.user_id = ?"
    params = [session["user_id"]]

    status = request.args.get("status", "")
    if status:
        if status not in STATUSES:
            return error("Неизвестный статус фильма", 400)
        sql += " AND m.status = ?"
        params.append(status)

    genre_id = request.args.get("genre_id", "")
    if genre_id:
        sql += " AND m.genre_id = ?"
        params.append(to_int(genre_id))

    q = request.args.get("q", "").strip()
    if q:
        # LIKE в SQLite не различает регистр только у латинских букв,
        # поэтому сравниваются названия в нижнем регистре (функция lower_ru)
        sql += " AND lower_ru(m.title) LIKE ?"
        params.append(f"%{q.lower()}%")

    sort = request.args.get("sort", "added")
    sql += " ORDER BY " + SORTS.get(sort, SORTS["added"])
    rows = get_db().execute(sql, params).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/movies")
@login_required
def create_movie():
    movie, msg = validate_movie(request.get_json(silent=True) or {})
    if msg:
        return error(msg, 400)
    if is_duplicate(movie):
        return error("Этот фильм уже есть в вашем списке", 409)
    watched_at = date.today().isoformat() if movie["status"] == "watched" else None
    db = get_db()
    cur = db.execute(
        """INSERT INTO movies (user_id, title, year, genre_id, director,
                               priority, status, rating, note, watched_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (session["user_id"], movie["title"], movie["year"], movie["genre_id"],
         movie["director"], movie["priority"], movie["status"],
         movie["rating"], movie["note"], watched_at),
    )
    db.commit()
    return jsonify(find_movie(cur.lastrowid)), 201


@app.get("/api/movies/<int:movie_id>")
@login_required
def get_movie(movie_id):
    movie = find_movie(movie_id)
    if movie is None:
        return error("Фильм не найден", 404)
    return jsonify(movie)


@app.put("/api/movies/<int:movie_id>")
@login_required
def update_movie(movie_id):
    old = find_movie(movie_id)
    if old is None:
        return error("Фильм не найден", 404)
    movie, msg = validate_movie(request.get_json(silent=True) or {}, old)
    if msg:
        return error(msg, 400)
    if is_duplicate(movie, exclude_id=movie_id):
        return error("Этот фильм уже есть в вашем списке", 409)
    if movie["status"] == "watched":
        watched_at = old["watched_at"] or date.today().isoformat()
    else:
        watched_at = None
    db = get_db()
    db.execute(
        """UPDATE movies SET title = ?, year = ?, genre_id = ?, director = ?, priority = ?,
                             status = ?, rating = ?, note = ?, watched_at = ?
           WHERE id = ? AND user_id = ?""",
        (movie["title"], movie["year"], movie["genre_id"], movie["director"], movie["priority"],
         movie["status"], movie["rating"], movie["note"], watched_at, movie_id, session["user_id"]),
    )
    db.commit()
    return jsonify(find_movie(movie_id))


@app.patch("/api/movies/<int:movie_id>/watched")
@login_required
def mark_watched(movie_id):
    """Отметить фильм просмотренным и (необязательно) поставить оценку."""
    if find_movie(movie_id) is None:
        return error("Фильм не найден", 404)
    rating = (request.get_json(silent=True) or {}).get("rating")
    if rating in (None, ""):
        rating = None
    else:
        rating = to_int(rating)
        if rating is None or not 1 <= rating <= 10:
            return error("Оценка должна быть числом от 1 до 10", 400)
    db = get_db()
    db.execute(
        "UPDATE movies SET status = 'watched', rating = ?, watched_at = ?"
        " WHERE id = ? AND user_id = ?",
        (rating, date.today().isoformat(), movie_id, session["user_id"]),
    )
    db.commit()
    return jsonify(find_movie(movie_id))


@app.delete("/api/movies/<int:movie_id>")
@login_required
def delete_movie(movie_id):
    if find_movie(movie_id) is None:
        return error("Фильм не найден", 404)
    db = get_db()
    db.execute("DELETE FROM movies WHERE id = ? AND user_id = ?",
               (movie_id, session["user_id"]))
    db.commit()
    return jsonify({"message": "Фильм удалён из списка"})


@app.get("/api/movies/random")
@login_required
def random_movie():
    """Случайный фильм из тех, что ещё не просмотрены."""
    row = get_db().execute(MOVIE_SELECT + " WHERE m.user_id = ? AND m.status = 'planned' ORDER BY RANDOM() LIMIT 1",
                           (session["user_id"],)).fetchone()
    if row is None:
        return error("В списке нет непросмотренных фильмов", 404)
    return jsonify(dict(row))


@app.get("/api/stats")
@login_required
def stats():
    db = get_db()
    uid = session["user_id"]
    row = db.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(status = 'planned'), 0) AS planned,
                  COALESCE(SUM(status = 'watched'), 0) AS watched,
                  ROUND(AVG(rating), 1) AS avg_rating
           FROM movies WHERE user_id = ?""", (uid,)).fetchone()
    by_genre = db.execute(
        """SELECT COALESCE(g.name, 'Без жанра') AS genre, COUNT(*) AS count
           FROM movies m LEFT JOIN genres g ON g.id = m.genre_id
           WHERE m.user_id = ?
           GROUP BY genre ORDER BY count DESC, genre""", (uid,)).fetchall()
    result = dict(row)
    result["by_genre"] = [dict(r) for r in by_genre]
    return jsonify(result)


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return error("Адрес не найден", 404)
    return e


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="КиноСписок — список фильмов к просмотру")
    parser.add_argument("--port", type=int, default=5000, help="порт сервера (по умолчанию 5000)")
    parser.add_argument("--db", default=app.config["DATABASE"], help="файл базы данных SQLite")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер при запуске")
    args = parser.parse_args()

    app.config["DATABASE"] = args.db
    database.init_db(args.db)
    url = f"http://127.0.0.1:{args.port}"
    print(f"КиноСписок запущен: {url}")
    print("Демо-вход: логин demo, пароль demo123. Для остановки нажмите Ctrl+C.")
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=args.port)
