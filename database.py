"""Работа с базой данных SQLite: подключение, создание таблиц, тестовые данные."""

import sqlite3
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
SCHEMA_FILE = BASE_DIR / "schema.sql"

GENRES = [
    "Боевик", "Детектив", "Документальный", "Драма", "Комедия", "Мелодрама",
    "Мультфильм", "Приключения", "Триллер", "Ужасы", "Фантастика", "Фэнтези",
]

# Демонстрационный пользователь и его список (чтобы приложение не было пустым при первом запуске)
DEMO_LOGIN = "demo"
DEMO_PASSWORD = "demo123"
DEMO_MOVIES = [
    # название, год, жанр, режиссёр, приоритет, статус, оценка, заметка, добавлен, просмотрен
    ("Зелёная миля", 1999, "Драма", "Фрэнк Дарабонт", 2, "watched", 10, None, "2026-09-15", "2026-09-20"),
    ("Брат", 1997, "Драма", "Алексей Балабанов", 2, "watched", 9, None, "2026-09-18", "2026-10-03"),
    ("Интерстеллар", 2014, "Фантастика", "Кристофер Нолан", 1, "planned", None, "Посоветовал Дима", "2026-09-22", None),
    ("Остров проклятых", 2010, "Триллер", "Мартин Скорсезе", 2, "planned", None, None, "2026-09-30", None),
    ("Джентльмены", 2019, "Комедия", "Гай Ричи", 2, "watched", 8, None, "2026-10-05", "2026-10-18"),
    ("Унесённые призраками", 2001, "Мультфильм", "Хаяо Миядзаки", 3, "planned", None,
     "Посмотреть вместе с сестрой", "2026-10-12", None),
    ("Иван Васильевич меняет профессию", 1973, "Комедия", "Леонид Гайдай", 3, "watched", 9, None,
     "2026-10-20", "2026-11-01"),
    ("Достать ножи", 2019, "Детектив", "Райан Джонсон", 2, "planned", None, None, "2026-10-26", None),
    ("Паразиты", 2019, "Триллер", "Пон Джун-хо", 2, "watched", 7, None, "2026-10-29", "2026-11-08"),
    ("Бегущий по лезвию 2049", 2017, "Фантастика", "Дени Вильнёв", 2, "planned", None, None, "2026-11-02", None),
    ("Оппенгеймер", 2023, "Драма", "Кристофер Нолан", 1, "watched", 8, None, "2026-11-05", "2026-11-14"),
    ("Ла-Ла Ленд", 2016, "Мелодрама", "Дэмьен Шазелл", 3, "planned", None, None, "2026-11-10", None),
    ("Дюна: Часть вторая", 2024, "Фантастика", "Дени Вильнёв", 1, "planned", None,
     "Сначала пересмотреть первую часть", "2026-11-16", None),
]


def lower_ru(text):
    """Перевод строки в нижний регистр для запросов.

    Встроенные функции SQLite lower() и LIKE не учитывают регистр только у латинских букв,
    поэтому для поиска по русским названиям регистрируется своя функция.
    """
    return text.lower() if isinstance(text, str) else text


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("lower_ru", 1, lower_ru)
    return conn


def get_db():
    """Подключение к БД на время обработки одного запроса."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path, demo=True):
    """Создаёт таблицы (если их ещё нет), заполняет справочник жанров и при необходимости демо-данные."""
    conn = connect(path)
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.executemany("INSERT OR IGNORE INTO genres (name) VALUES (?)", [(name,) for name in GENRES])
    if demo:
        add_demo_data(conn)
    conn.commit()
    conn.close()


def add_demo_data(conn):
    if conn.execute("SELECT 1 FROM users WHERE login = ?", (DEMO_LOGIN,)).fetchone():
        return
    cur = conn.execute("INSERT INTO users (login, password_hash) VALUES (?, ?)",
                       (DEMO_LOGIN, generate_password_hash(DEMO_PASSWORD)))
    user_id = cur.lastrowid
    genre_ids = {row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM genres")}
    for title, year, genre, director, priority, status, rating, note, added, watched in DEMO_MOVIES:
        conn.execute(
            """INSERT INTO movies (user_id, title, year, genre_id, director, priority, status,
                                   rating, note, added_at, watched_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, title, year, genre_ids[genre], director, priority, status, rating, note, added, watched),
        )
