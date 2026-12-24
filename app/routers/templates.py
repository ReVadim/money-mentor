from datetime import date

from fastapi.templating import Jinja2Templates

from ..themes import empty_theme_state, theme_state

RU_MONTHS = (
    "янв.",
    "февр.",
    "мар.",
    "апр.",
    "мая",
    "июн.",
    "июл.",
    "авг.",
    "сент.",
    "окт.",
    "нояб.",
    "дек.",
)
EN_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def rub(value) -> str:
    return f"{int(value):,}".replace(",", " ") + " ₽"


def day_month(value: date, lang: str) -> str:
    months = EN_MONTHS if lang == "en" else RU_MONTHS
    return f"{value.day} {months[value.month - 1]}"


def theme_ctx(request):
    user = getattr(request.state, "user", None)
    return theme_state(user) if user is not None else empty_theme_state()


templates = Jinja2Templates(directory="app/templates")
templates.env.filters["rub"] = rub
templates.env.filters["day_month"] = day_month
templates.env.globals["theme_state"] = theme_ctx
