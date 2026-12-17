"""Тесты операций со списком фильмов (CRUD), фильтров, случайного фильма и статистики."""

from conftest import add_movie, genre_id


# ---------- Create

def test_add_movie(user):
    movie = add_movie(user, genre_id=genre_id(user, "Фантастика"), director="Кристофер Нолан")
    assert movie["id"] > 0
    assert movie["title"] == "Интерстеллар"
    assert movie["genre"] == "Фантастика"
    assert movie["status"] == "planned"
    assert movie["rating"] is None


def test_add_movie_without_title(user):
    response = user.post("/api/movies", json={"title": "   ", "year": 2014})
    assert response.status_code == 400


def test_add_movie_wrong_year(user):
    assert user.post("/api/movies", json={"title": "Фильм", "year": 1700}).status_code == 400
    assert user.post("/api/movies", json={"title": "Фильм", "year": "abc"}).status_code == 400


def test_add_movie_wrong_genre(user):
    response = user.post("/api/movies", json={"title": "Фильм", "genre_id": 999})
    assert response.status_code == 400


def test_add_movie_wrong_priority(user):
    response = user.post("/api/movies", json={"title": "Фильм", "priority": 5})
    assert response.status_code == 400


def test_add_duplicate(user):
    add_movie(user)
    response = user.post("/api/movies", json={"title": "Интерстеллар", "year": 2014})
    assert response.status_code == 409


def test_add_duplicate_without_year(user):
    user.post("/api/movies", json={"title": "Матрица"})
    response = user.post("/api/movies", json={"title": "Матрица"})
    assert response.status_code == 409


def test_add_duplicate_other_case(user):
    add_movie(user)
    response = user.post("/api/movies", json={"title": "интерстеллар", "year": 2014})
    assert response.status_code == 409


# ---------- Read

def test_get_movie(user):
    movie = add_movie(user)
    response = user.get(f"/api/movies/{movie['id']}")
    assert response.status_code == 200
    assert response.get_json()["title"] == "Интерстеллар"


def test_get_missing_movie(user):
    assert user.get("/api/movies/12345").status_code == 404


def test_filter_by_status(user):
    add_movie(user, title="Брат", year=1997)
    second = add_movie(user, title="Брат 2", year=2000)
    user.patch(f"/api/movies/{second['id']}/watched", json={"rating": 8})
    planned = user.get("/api/movies?status=planned").get_json()
    watched = user.get("/api/movies?status=watched").get_json()
    assert [m["title"] for m in planned] == ["Брат"]
    assert [m["title"] for m in watched] == ["Брат 2"]


def test_filter_by_genre(user):
    add_movie(user, title="Джентльмены", year=2019, genre_id=genre_id(user, "Комедия"))
    add_movie(user, title="Дюна", year=2021, genre_id=genre_id(user, "Фантастика"))
    result = user.get(f"/api/movies?genre_id={genre_id(user, 'Комедия')}").get_json()
    assert [m["title"] for m in result] == ["Джентльмены"]


def test_search_ignores_case(user):
    add_movie(user, title="Интерстеллар")
    add_movie(user, title="Остров проклятых", year=2010)
    result = user.get("/api/movies?q=интер").get_json()
    assert [m["title"] for m in result] == ["Интерстеллар"]


def test_sort_by_title(user):
    for title in ("Паразиты", "Брат", "Оппенгеймер"):
        add_movie(user, title=title, year=2000)
    result = user.get("/api/movies?sort=title").get_json()
    assert [m["title"] for m in result] == ["Брат", "Оппенгеймер", "Паразиты"]


def test_sort_by_priority(user):
    add_movie(user, title="Низкий", priority=3)
    add_movie(user, title="Высокий", priority=1)
    add_movie(user, title="Средний", priority=2)
    result = user.get("/api/movies?sort=priority").get_json()
    assert [m["title"] for m in result] == ["Высокий", "Средний", "Низкий"]


# ---------- Update

def test_update_movie(user):
    movie = add_movie(user)
    data = {"title": "Интерстеллар", "year": 2014, "priority": 3, "note": "Посмотреть на большом экране"}
    response = user.put(f"/api/movies/{movie['id']}", json=data)
    assert response.status_code == 200
    assert response.get_json()["priority"] == 3
    assert response.get_json()["note"] == "Посмотреть на большом экране"


def test_update_missing_movie(user):
    response = user.put("/api/movies/12345", json={"title": "Фильм"})
    assert response.status_code == 404


def test_mark_watched(user):
    movie = add_movie(user)
    response = user.patch(f"/api/movies/{movie['id']}/watched", json={"rating": 9})
    data = response.get_json()
    assert response.status_code == 200
    assert data["status"] == "watched"
    assert data["rating"] == 9
    assert data["watched_at"] is not None


def test_mark_watched_wrong_rating(user):
    movie = add_movie(user)
    assert user.patch(f"/api/movies/{movie['id']}/watched", json={"rating": 11}).status_code == 400
    assert user.patch(f"/api/movies/{movie['id']}/watched", json={"rating": 0}).status_code == 400


def test_return_to_planned_clears_rating(user):
    movie = add_movie(user)
    user.patch(f"/api/movies/{movie['id']}/watched", json={"rating": 7})
    data = {"title": "Интерстеллар", "year": 2014, "priority": 1, "status": "planned", "rating": 7}
    result = user.put(f"/api/movies/{movie['id']}", json=data).get_json()
    assert result["status"] == "planned"
    assert result["rating"] is None
    assert result["watched_at"] is None


# ---------- Delete

def test_delete_movie(user):
    movie = add_movie(user)
    assert user.delete(f"/api/movies/{movie['id']}").status_code == 200
    assert user.get(f"/api/movies/{movie['id']}").status_code == 404
    assert user.get("/api/movies").get_json() == []


def test_delete_missing_movie(user):
    assert user.delete("/api/movies/12345").status_code == 404


# ---------- случайный фильм и статистика

def test_random_only_planned(user):
    add_movie(user, title="Брат", year=1997)
    watched = add_movie(user, title="Брат 2", year=2000)
    user.patch(f"/api/movies/{watched['id']}/watched", json={"rating": 8})
    for _ in range(10):
        assert user.get("/api/movies/random").get_json()["title"] == "Брат"


def test_random_empty_list(user):
    assert user.get("/api/movies/random").status_code == 404


def test_stats(user):
    first = add_movie(user, title="Брат", year=1997, genre_id=genre_id(user, "Драма"))
    second = add_movie(user, title="Брат 2", year=2000, genre_id=genre_id(user, "Драма"))
    add_movie(user, title="Дюна", year=2021, genre_id=genre_id(user, "Фантастика"))
    user.patch(f"/api/movies/{first['id']}/watched", json={"rating": 9})
    user.patch(f"/api/movies/{second['id']}/watched", json={"rating": 8})
    stats = user.get("/api/stats").get_json()
    assert stats["total"] == 3
    assert stats["planned"] == 1
    assert stats["watched"] == 2
    assert stats["avg_rating"] == 8.5
    assert stats["by_genre"][0] == {"genre": "Драма", "count": 2}


def test_stats_empty(user):
    stats = user.get("/api/stats").get_json()
    assert stats == {"total": 0, "planned": 0, "watched": 0, "avg_rating": None, "by_genre": []}


def test_genres(user):
    names = [g["name"] for g in user.get("/api/genres").get_json()]
    assert len(names) == 12
    assert "Фантастика" in names
