from fastapi.templating import Jinja2Templates


def rub(value) -> str:
    return f"{int(value):,}".replace(",", " ") + " ₽"


templates = Jinja2Templates(directory="app/templates")
templates.env.filters["rub"] = rub
