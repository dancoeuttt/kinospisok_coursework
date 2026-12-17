"""Общие фикстуры: у каждого теста своя временная база данных."""

import pytest

import database
from app import app as flask_app


@pytest.fixture
def client(tmp_path):
    db_path = tmp_path / "test.db"
    flask_app.config.update(TESTING=True, DATABASE=str(db_path))
    database.init_db(str(db_path), demo=False)
    with flask_app.test_client() as test_client:
        yield test_client


@pytest.fixture
def user(client):
    """Клиент, вошедший в систему под новым пользователем."""
    response = client.post("/api/register", json={"login": "tester", "password": "secret1"})
    assert response.status_code == 201
    return client


def add_movie(client, **fields):
    data = {"title": "Интерстеллар", "year": 2014, "priority": 1}
    data.update(fields)
    response = client.post("/api/movies", json=data)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def genre_id(client, name):
    genres = client.get("/api/genres").get_json()
    return next(g["id"] for g in genres if g["name"] == name)
