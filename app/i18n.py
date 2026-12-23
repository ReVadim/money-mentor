SUPPORTED_LANGUAGES = ("ru", "en")
DEFAULT_LANGUAGE = "ru"

TRANSLATIONS: dict[str, dict[str, str]] = {
    "ru": {
        "app.subtitle": "Финансовый наставник",
        "nav.balance": "Остаток",
        "nav.forecast": "Прогноз",
        "nav.settings": "Настройки",
        "nav.help": "Справка",
        "index.skeleton": (
            "Каркас приложения развёрнут. Авторизация готова (M1), "
            "константные платежи появятся на этапе M2."
        ),
        "index.stage": "Текущий этап: M1 — аутентификация",
        "auth.login_title": "Вход",
        "auth.register_title": "Регистрация",
        "auth.login": "Логин",
        "auth.password": "Пароль",
        "auth.invite_code": "Инвайт-код",
        "auth.login_btn": "Войти",
        "auth.register_btn": "Создать аккаунт",
        "auth.no_account": "Нет аккаунта? Зарегистрироваться",
        "auth.has_account": "Уже есть аккаунт? Войти",
        "auth.first_admin_hint": (
            "Первый зарегистрированный пользователь становится администратором."
        ),
        "auth.invite_hint": "Регистрация доступна только по инвайт-коду.",
        "auth.error_invalid": "Неверный логин или пароль.",
        "auth.error_bad_login": "Логин: 3–40 символов, латиница, цифры, . _ -",
        "auth.error_short_password": "Пароль должен быть не короче 6 символов.",
        "auth.error_login_exists": "Такой логин уже занят.",
        "auth.error_bad_invite": "Инвайт-код неверный или уже использован.",
        "auth.logout": "Выйти",
    },
    "en": {
        "app.subtitle": "Financial mentor",
        "nav.balance": "Balance",
        "nav.forecast": "Forecast",
        "nav.settings": "Settings",
        "nav.help": "Help",
        "index.skeleton": (
            "App skeleton is up. Authentication is done (M1), "
            "fixed payments arrive in milestone M2."
        ),
        "index.stage": "Current milestone: M1 — authentication",
        "auth.login_title": "Sign in",
        "auth.register_title": "Create account",
        "auth.login": "Login",
        "auth.password": "Password",
        "auth.invite_code": "Invite code",
        "auth.login_btn": "Sign in",
        "auth.register_btn": "Create account",
        "auth.no_account": "No account? Register",
        "auth.has_account": "Already registered? Sign in",
        "auth.first_admin_hint": "The first registered user becomes the administrator.",
        "auth.invite_hint": "Registration requires an invite code.",
        "auth.error_invalid": "Invalid login or password.",
        "auth.error_bad_login": "Login: 3–40 chars, letters, digits, . _ -",
        "auth.error_short_password": "Password must be at least 6 characters.",
        "auth.error_login_exists": "This login is already taken.",
        "auth.error_bad_invite": "Invite code is invalid or already used.",
        "auth.logout": "Log out",
    },
}


def normalize(lang: str | None) -> str:
    return lang if lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def translate(lang: str, key: str) -> str:
    return TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS[DEFAULT_LANGUAGE].get(key) or key
