// КиноСписок — клиентская часть главной страницы.
// Все данные берутся с сервера через REST API (fetch), страница не перезагружается.

const PRIORITY_NAMES = {1: "Высокий", 2: "Средний", 3: "Низкий"};
const STATUS_NAMES = {planned: "Хочу посмотреть", watched: "Просмотрено"};

// текущие фильтры списка
const filters = {status: "", genre_id: "", q: "", sort: "added"};
let editId = null;      // id фильма, который редактируется (null - добавление нового)
let watchedId = null;   // id фильма, который отмечается просмотренным
let randomMovie = null;

const $ = (id) => document.getElementById(id);


// ---------- обращение к серверу

async function api(url, method = "GET", body = null) {
    const options = {method, headers: {}};
    if (body !== null) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    if (response.status === 401) {
        window.location.href = "/login";
        throw new Error("Нужно войти в систему");
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(data.error || "Ошибка сервера");
    }
    return data;
}


// ---------- вспомогательные функции

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
}

function toast(message, isError = false) {
    const el = $("toast");
    el.textContent = message;
    el.classList.toggle("error", isError);
    el.classList.remove("hidden");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => el.classList.add("hidden"), 2500);
}

function fillRatingSelects() {
    document.querySelectorAll(".rating-select").forEach((select) => {
        select.innerHTML = '<option value="">без оценки</option>';
        for (let i = 10; i >= 1; i--) {
            select.innerHTML += `<option value="${i}">${i}</option>`;
        }
    });
}


// ---------- загрузка данных

async function loadUser() {
    const user = await api("/api/me");
    $("user-login").textContent = user.login;
}

async function loadGenres() {
    const genres = await api("/api/genres");
    for (const g of genres) {
        $("genre-filter").add(new Option(g.name, g.id));
        $("genre-select").add(new Option(g.name, g.id));
    }
}

async function loadStats() {
    const s = await api("/api/stats");
    $("st-total").textContent = s.total;
    $("st-planned").textContent = s.planned;
    $("st-watched").textContent = s.watched;
    $("st-rating").textContent = s.avg_rating === null ? "–" : String(s.avg_rating).replace(".", ",");
}

async function loadMovies() {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) {
        if (value) params.append(key, value);
    }
    const movies = await api("/api/movies?" + params.toString());
    renderMovies(movies);
}

function renderMovies(movies) {
    const body = $("movies-body");
    body.innerHTML = "";
    for (const m of movies) {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>
                <div class="movie-title">${escapeHtml(m.title)}</div>
                ${m.note ? `<div class="movie-note">${escapeHtml(m.note)}</div>` : ""}
            </td>
            <td>${m.year || "–"}</td>
            <td>${escapeHtml(m.genre || "–")}</td>
            <td>${escapeHtml(m.director || "–")}</td>
            <td><span class="badge prio-${m.priority}">${PRIORITY_NAMES[m.priority]}</span></td>
            <td><span class="badge badge-${m.status}">${STATUS_NAMES[m.status]}</span></td>
            <td class="rating">${m.rating ? m.rating + "/10" : "–"}</td>
            <td>
                <div class="actions">
                    ${m.status === "planned"
                        ? `<button class="icon-btn ok" title="Отметить просмотренным" data-action="watched">✓</button>`
                        : ""}
                    <button class="icon-btn" title="Изменить" data-action="edit">✎</button>
                    <button class="icon-btn del" title="Удалить" data-action="delete">✕</button>
                </div>
            </td>`;
        tr.querySelectorAll("[data-action]").forEach((btn) => {
            btn.addEventListener("click", () => onAction(btn.dataset.action, m));
        });
        body.appendChild(tr);
    }
    const empty = $("empty");
    if (movies.length === 0) {
        const searching = filters.status || filters.genre_id || filters.q;
        empty.textContent = searching
            ? "Ничего не найдено. Попробуйте изменить условия поиска."
            : "Список пока пуст. Нажмите «Добавить фильм», чтобы добавить первый фильм.";
        empty.classList.remove("hidden");
    } else {
        empty.classList.add("hidden");
    }
}

async function refresh() {
    try {
        await Promise.all([loadMovies(), loadStats()]);
    } catch (e) {
        toast(e.message, true);
    }
}


// ---------- действия со строкой списка

function onAction(action, movie) {
    if (action === "edit") openMovieForm(movie);
    if (action === "watched") openWatched(movie);
    if (action === "delete") deleteMovie(movie);
}

async function deleteMovie(movie) {
    if (!confirm(`Удалить фильм «${movie.title}» из списка?`)) return;
    try {
        await api(`/api/movies/${movie.id}`, "DELETE");
        toast("Фильм удалён");
        refresh();
    } catch (e) {
        toast(e.message, true);
    }
}


// ---------- форма добавления / редактирования

function updateRatingVisibility() {
    const watched = $("status-select").value === "watched";
    $("rating-row").classList.toggle("hidden", !watched);
}

function openMovieForm(movie = null) {
    const form = $("movie-form");
    form.reset();
    $("movie-error").classList.add("hidden");
    editId = movie ? movie.id : null;
    $("movie-form-title").textContent = movie ? "Изменение фильма" : "Новый фильм";
    if (movie) {
        form.title.value = movie.title;
        form.year.value = movie.year || "";
        form.genre_id.value = movie.genre_id || "";
        form.director.value = movie.director || "";
        form.priority.value = movie.priority;
        form.status.value = movie.status;
        form.rating.value = movie.rating || "";
        form.note.value = movie.note || "";
    }
    updateRatingVisibility();
    $("movie-dialog").showModal();
    form.title.focus();
}

async function saveMovie(event) {
    event.preventDefault();
    const form = $("movie-form");
    const data = {
        title: form.title.value,
        year: form.year.value,
        genre_id: form.genre_id.value,
        director: form.director.value,
        priority: form.priority.value,
        status: form.status.value,
        rating: form.rating.value,
        note: form.note.value,
    };
    try {
        if (editId) {
            await api(`/api/movies/${editId}`, "PUT", data);
            toast("Изменения сохранены");
        } else {
            await api("/api/movies", "POST", data);
            toast("Фильм добавлен в список");
        }
        $("movie-dialog").close();
        refresh();
    } catch (e) {
        $("movie-error").textContent = e.message;
        $("movie-error").classList.remove("hidden");
    }
}


// ---------- отметка о просмотре

function openWatched(movie) {
    watchedId = movie.id;
    $("watched-title").textContent = `«${movie.title}»` + (movie.year ? ` (${movie.year})` : "");
    $("watched-form").reset();
    $("watched-dialog").showModal();
}

async function saveWatched(event) {
    event.preventDefault();
    const rating = $("watched-form").rating.value;
    try {
        await api(`/api/movies/${watchedId}/watched`, "PATCH", {rating: rating});
        $("watched-dialog").close();
        toast("Фильм отмечен как просмотренный");
        refresh();
    } catch (e) {
        toast(e.message, true);
    }
}


// ---------- случайный фильм

async function showRandom() {
    try {
        randomMovie = await api("/api/movies/random");
    } catch (e) {
        toast(e.message, true);
        return;
    }
    const m = randomMovie;
    const info = [m.year, m.genre, m.director].filter(Boolean).map(escapeHtml).join(" · ");
    $("random-card").innerHTML = `
        <div class="r-title">${escapeHtml(m.title)}</div>
        <div class="r-info">${info || "нет дополнительных сведений"}</div>
        ${m.note ? `<div class="r-info">Заметка: ${escapeHtml(m.note)}</div>` : ""}
        <div class="r-info">Приоритет: ${PRIORITY_NAMES[m.priority].toLowerCase()}</div>`;
    const dialog = $("random-dialog");
    if (!dialog.open) dialog.showModal();
}


// ---------- обработчики событий

document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
        document.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        filters.status = chip.dataset.status;
        loadMovies().catch((e) => toast(e.message, true));
    });
});

let searchTimer = null;
$("search").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {           // запрос уходит, когда пользователь перестал печатать
        filters.q = e.target.value.trim();
        loadMovies().catch((err) => toast(err.message, true));
    }, 300);
});

$("genre-filter").addEventListener("change", (e) => {
    filters.genre_id = e.target.value;
    loadMovies().catch((err) => toast(err.message, true));
});

$("sort").addEventListener("change", (e) => {
    filters.sort = e.target.value;
    loadMovies().catch((err) => toast(err.message, true));
});

$("add-btn").addEventListener("click", () => openMovieForm());
$("status-select").addEventListener("change", updateRatingVisibility);
$("movie-form").addEventListener("submit", saveMovie);
$("watched-form").addEventListener("submit", saveWatched);
$("random-btn").addEventListener("click", showRandom);
$("random-again").addEventListener("click", showRandom);
$("random-watched").addEventListener("click", () => {
    $("random-dialog").close();
    if (randomMovie) openWatched(randomMovie);
});

document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest("dialog").close());
});

$("logout-btn").addEventListener("click", async () => {
    await api("/api/logout", "POST");
    window.location.href = "/login";
});


// ---------- запуск

fillRatingSelects();
loadUser()
    .then(loadGenres)
    .then(refresh)
    .catch((e) => toast(e.message, true));
