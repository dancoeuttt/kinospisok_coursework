-- Структура базы данных приложения «КиноСписок» (SQLite)

-- Пользователи приложения
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Справочник жанров
CREATE TABLE IF NOT EXISTS genres (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT    NOT NULL UNIQUE
);

-- Фильмы в списках пользователей
-- priority: 1 - высокий, 2 - средний, 3 - низкий
-- status: planned - хочу посмотреть, watched - просмотрено
CREATE TABLE IF NOT EXISTS movies (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      TEXT    NOT NULL,
    year       INTEGER,
    genre_id   INTEGER REFERENCES genres (id),
    director   TEXT,
    priority   INTEGER NOT NULL DEFAULT 2 CHECK (priority IN (1, 2, 3)),
    status     TEXT    NOT NULL DEFAULT 'planned'
                       CHECK (status IN ('planned', 'watched')),
    rating     INTEGER CHECK (rating BETWEEN 1 AND 10),
    note       TEXT,
    added_at   TEXT    NOT NULL DEFAULT (date('now', 'localtime')),
    watched_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_movies_user ON movies (user_id);
