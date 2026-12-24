from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..deps import lang_from_request, require_user
from ..i18n import translate
from ..sources import (
    ICON_CHOICES,
    NAME_MAX,
    SHORT_MAX,
    create_source,
    delete_source,
    list_sources,
)
from .templates import templates

router = APIRouter()


def _render(
    request: Request,
    lang: str,
    user,
    error: str | None = None,
    values: dict | None = None,
):
    with request.app.state.db.connect() as conn:
        sources = list_sources(conn, user["id"])
    return templates.TemplateResponse(
        request,
        "sources.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "sources": sources,
            "icons": ICON_CHOICES,
            "short_max": SHORT_MAX,
            "name_max": NAME_MAX,
            "error": translate(lang, error) if error else None,
            "values": values or {},
        },
    )


@router.get("/add/source")
def sources_page(request: Request, user=Depends(require_user), err: str = ""):
    request.state.user = user
    lang = lang_from_request(request, None)
    errors = {
        "short": "sources.error_short",
        "invalid": "sources.error_invalid",
    }
    return _render(request, lang, user, errors.get(err))


@router.post("/add/source")
def create(
    request: Request,
    user=Depends(require_user),
    short_name: str = Form(""),
    name: str = Form(""),
    icon: str = Form(""),
):
    request.state.user = user
    short_name = short_name.strip()
    name = name.strip()
    if not short_name or len(short_name) > SHORT_MAX:
        return RedirectResponse("/add/source?err=short", status_code=303)
    if len(name) > NAME_MAX:
        return RedirectResponse("/add/source?err=invalid", status_code=303)
    if icon not in ICON_CHOICES:
        return RedirectResponse("/add/source?err=invalid", status_code=303)
    with request.app.state.db.connect() as conn:
        create_source(conn, user["id"], short_name, name, icon)
    return RedirectResponse("/add", status_code=303)


@router.post("/add/source/delete")
def remove(request: Request, user=Depends(require_user), source_id: str = Form("")):
    request.state.user = user
    try:
        sid = int(source_id)
    except ValueError:
        sid = 0
    with request.app.state.db.connect() as conn:
        delete_source(conn, user["id"], sid)
    return RedirectResponse("/add/source", status_code=303)
