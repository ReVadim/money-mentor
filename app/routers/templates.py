from fastapi.templating import Jinja2Templates

from ..themes import empty_theme_state, theme_state


def rub(value) -> str:
    return f"{int(value):,}".replace(",", " ") + " ₽"


def theme_ctx(request):
    user = getattr(request.state, "user", None)
    return theme_state(user) if user is not None else empty_theme_state()


templates = Jinja2Templates(directory="app/templates")
templates.env.filters["rub"] = rub
templates.env.globals["theme_state"] = theme_ctx
