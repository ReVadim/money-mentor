from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..clock import local_today
from ..deps import lang_from_request, require_user
from ..i18n import translate
from ..ledger import add_transaction
from ..sources import get_source, list_sources
from .templates import templates

router = APIRouter()


def _parse_amount(raw: str) -> int | None:
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def _render_calc(request: Request, mode: str, err: str = ""):
    lang = lang_from_request(request, None)
    error_key = {"amount": "calc.error_amount", "source": "calc.error_source"}.get(err, "")
    user = request.state.user
    with request.app.state.db.connect() as conn:
        sources = list_sources(conn, user["id"])
    return templates.TemplateResponse(
        request,
        "calculator.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "mode": mode,
            "error": translate(lang, error_key) if error_key else None,
            "sources": sources,
        },
    )


@router.get("/add")
def add_form(request: Request, err: str = "", user=Depends(require_user)):
    request.state.user = user
    return _render_calc(request, "income", err)


@router.post("/add")
def add_income(
    request: Request,
    user=Depends(require_user),
    amount: str = Form(""),
    source_id: str = Form(""),
):
    value = _parse_amount(amount)
    if value is None:
        return RedirectResponse("/add?err=amount", status_code=303)
    sid = None
    if source_id:
        try:
            sid = int(source_id)
        except ValueError:
            sid = -1
        with request.app.state.db.connect() as conn:
            if get_source(conn, user["id"], sid) is None:
                return RedirectResponse(f"/add?err=source&amount={value}", status_code=303)
    today = local_today(user["timezone"])
    with request.app.state.db.connect() as conn:
        add_transaction(conn, user["id"], "income", value, today, income_source_id=sid)
    return RedirectResponse("/", status_code=303)


@router.get("/minus")
def minus_form(request: Request, err: str = "", user=Depends(require_user)):
    request.state.user = user
    return _render_calc(request, "expense", err)


@router.post("/minus")
def add_expense(request: Request, user=Depends(require_user), amount: str = Form("")):
    value = _parse_amount(amount)
    if value is None:
        return RedirectResponse("/minus?err=amount", status_code=303)
    today = local_today(user["timezone"])
    with request.app.state.db.connect() as conn:
        add_transaction(conn, user["id"], "expense", value, today)
    return RedirectResponse("/", status_code=303)
