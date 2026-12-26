import html
from datetime import date

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from ..config import STATIC_VERSION
from ..sources import CUSTOM_ICONS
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
RU_MONTHS_FULL = (
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
)
EN_MONTHS_FULL = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)



DATE_FORMATS = ("long", "dmy", "ymd", "dm", "d", "none")


def format_date(value: date, fmt: str | None, lang: str) -> str:
    if fmt == "none":
        return ""
    if fmt == "dmy":
        return f"{value.day:02d}-{value.month:02d}-{value.year}"
    if fmt == "ymd":
        return f"{value.year}-{value.month:02d}-{value.day:02d}"
    if fmt == "dm":
        return f"{value.day:02d}.{value.month:02d}"
    if fmt == "d":
        return str(value.day)
    months = EN_MONTHS if lang == "en" else RU_MONTHS
    return f"{value.day} {months[value.month - 1]} {value.year}"


def num(value) -> str:
    return f"{int(value):,}".replace(",", " ")


def rub(value) -> str:
    return num(value) + " ₽"


def day_month(value: date, lang: str) -> str:
    months = EN_MONTHS if lang == "en" else RU_MONTHS
    return f"{value.day} {months[value.month - 1]}"


def source_icon(icon: str | None) -> Markup:
    if icon in CUSTOM_ICONS:
        return Markup(CUSTOM_ICONS[icon])
    return Markup(html.escape(icon or ""))


def source_icon_text(icon: str | None) -> str:
    if icon == "card_green":
        return "💳"
    return icon or ""


def theme_ctx(request):
    user = getattr(request.state, "user", None)
    return theme_state(user) if user is not None else empty_theme_state()


templates = Jinja2Templates(directory="app/templates")
templates.env.filters["num"] = num
templates.env.filters["rub"] = rub
templates.env.filters["day_month"] = day_month
templates.env.filters["fmt_date"] = format_date
templates.env.globals["theme_state"] = theme_ctx
templates.env.globals["static_version"] = STATIC_VERSION
templates.env.globals["source_icon"] = source_icon
templates.env.globals["source_icon_text"] = source_icon_text
