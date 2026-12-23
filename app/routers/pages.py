from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from ..config import APP_VERSION
from ..i18n import normalize, translate

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def resolve_lang(request: Request, query_lang: str | None, default: str) -> str:
    return normalize(query_lang or request.cookies.get("lang") or default)


@router.get("/")
def index(request: Request, lang: str | None = Query(default=None)):
    settings = request.app.state.settings
    current = resolve_lang(request, lang, settings.default_lang)
    response = templates.TemplateResponse(
        request,
        "index.html",
        {
            "lang": current,
            "t": lambda key: translate(current, key),
            "version": APP_VERSION,
        },
    )
    if lang and lang != request.cookies.get("lang"):
        response.set_cookie("lang", current, max_age=3600 * 365, samesite="lax")
    return response


@router.get("/lang/{code}")
def set_lang(code: str):
    return RedirectResponse(f"/?lang={normalize(code)}", status_code=303)


@router.get("/healthz")
def healthz():
    return {"status": "ok"}
