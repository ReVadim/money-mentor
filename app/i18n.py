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
            "Каркас приложения развёрнут. Авторизация появится на этапе M1, "
            "константные платежи — на M2."
        ),
        "index.stage": "Текущий этап: M0 — каркас",
    },
    "en": {
        "app.subtitle": "Financial mentor",
        "nav.balance": "Balance",
        "nav.forecast": "Forecast",
        "nav.settings": "Settings",
        "nav.help": "Help",
        "index.skeleton": (
            "App skeleton is up. Authentication arrives in milestone M1, fixed payments in M2."
        ),
        "index.stage": "Current milestone: M0 — skeleton",
    },
}


def normalize(lang: str | None) -> str:
    return lang if lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def translate(lang: str, key: str) -> str:
    return TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS[DEFAULT_LANGUAGE].get(key) or key
