// КиноСписок — страница входа и регистрации

let mode = "login";   // login - вход, register - регистрация

const form = document.getElementById("auth-form");
const errorBox = document.getElementById("auth-error");

function showError(message) {
    errorBox.textContent = message;
    errorBox.classList.remove("hidden");
}

document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        mode = tab.dataset.mode;
        document.getElementById("password2-row").classList.toggle("hidden", mode !== "register");
        document.getElementById("auth-submit").textContent = mode === "register" ? "Зарегистрироваться" : "Войти";
        errorBox.classList.add("hidden");
    });
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorBox.classList.add("hidden");
    const login = document.getElementById("login").value.trim();
    const password = document.getElementById("password").value;

    if (mode === "register" && password !== document.getElementById("password2").value) {
        showError("Пароли не совпадают");
        return;
    }

    try {
        const response = await fetch(mode === "register" ? "/api/register" : "/api/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({login, password}),
        });
        const data = await response.json();
        if (!response.ok) {
            showError(data.error || "Ошибка сервера");
            return;
        }
        window.location.href = "/";
    } catch (e) {
        showError("Сервер недоступен. Проверьте, что приложение запущено.");
    }
});
