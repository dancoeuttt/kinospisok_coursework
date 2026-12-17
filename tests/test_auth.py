"""Тесты регистрации, входа и разграничения доступа."""


def test_register(client):
    response = client.post("/api/register", json={"login": "ivan", "password": "qwerty1"})
    assert response.status_code == 201
    assert response.get_json()["login"] == "ivan"
    # после регистрации пользователь сразу вошёл в систему
    assert client.get("/api/me").get_json()["login"] == "ivan"


def test_register_same_login(client):
    client.post("/api/register", json={"login": "ivan", "password": "qwerty1"})
    response = client.post("/api/register", json={"login": "ivan", "password": "other12"})
    assert response.status_code == 409


def test_register_short_password(client):
    response = client.post("/api/register", json={"login": "ivan", "password": "123"})
    assert response.status_code == 400
    assert "Пароль" in response.get_json()["error"]


def test_register_short_login(client):
    response = client.post("/api/register", json={"login": "iv", "password": "qwerty1"})
    assert response.status_code == 400


def test_password_is_hashed(client):
    import sqlite3
    from flask import current_app
    client.post("/api/register", json={"login": "ivan", "password": "qwerty1"})
    with client.application.app_context():
        conn = sqlite3.connect(current_app.config["DATABASE"])
        stored = conn.execute("SELECT password_hash FROM users WHERE login = 'ivan'").fetchone()[0]
        conn.close()
    assert stored != "qwerty1"


def test_login_and_logout(client):
    client.post("/api/register", json={"login": "ivan", "password": "qwerty1"})
    client.post("/api/logout")
    assert client.get("/api/me").status_code == 401
    response = client.post("/api/login", json={"login": "ivan", "password": "qwerty1"})
    assert response.status_code == 200
    assert client.get("/api/me").status_code == 200


def test_login_wrong_password(client):
    client.post("/api/register", json={"login": "ivan", "password": "qwerty1"})
    client.post("/api/logout")
    response = client.post("/api/login", json={"login": "ivan", "password": "wrong11"})
    assert response.status_code == 401


def test_api_without_login(client):
    assert client.get("/api/movies").status_code == 401
    assert client.post("/api/movies", json={"title": "Брат"}).status_code == 401
    assert client.get("/api/stats").status_code == 401


def test_pages(client):
    # без входа главная страница перенаправляет на страницу входа
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert client.get("/login").status_code == 200


def test_user_sees_only_own_movies(client):
    client.post("/api/register", json={"login": "first", "password": "qwerty1"})
    movie = client.post("/api/movies", json={"title": "Брат", "year": 1997}).get_json()
    client.post("/api/logout")
    client.post("/api/register", json={"login": "second", "password": "qwerty1"})
    assert client.get("/api/movies").get_json() == []
    assert client.get(f"/api/movies/{movie['id']}").status_code == 404
    assert client.delete(f"/api/movies/{movie['id']}").status_code == 404
