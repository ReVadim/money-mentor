from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse

from ..config import APP_VERSION
from ..deps import current_user, lang_from_request
from ..i18n import translate
from .templates import templates

router = APIRouter()


@router.get("/")
def index(request: Request, lang: str | None = Query(default=None)):
    user = current_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    current = lang_from_request(request, lang)
    response = templates.TemplateResponse(
        request,
        "index.html",
        {
            "lang": current,
            "user": user,
            "t": lambda key: translate(current, key),
            "version": APP_VERSION,
        },
    )
    if lang and lang != request.cookies.get("lang"):
        response.set_cookie("lang", current, max_age=3600 * 365, samesite="lax")
    return response


@router.get("/lang/{code}")
def set_lang(code: str):
    return RedirectResponse(f"/?lang={code}", status_code=303)


@router.get("/healthz")
def healthz():
    return {"status": "ok"}
