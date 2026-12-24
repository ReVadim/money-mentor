from datetime import timedelta

from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse

from ..clock import local_today
from ..config import APP_VERSION
from ..debits import debited_today, run_for_user
from ..deps import current_user, lang_from_request
from ..forecast import build_forecast, income_averages
from ..i18n import HELP_SECTIONS, translate
from ..indicators import state_for
from ..ledger import balance
from ..schedule import next_payment
from .templates import templates

router = APIRouter()


@router.get("/help")
def help_page(request: Request):
    user = current_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    lang = lang_from_request(request, None)
    return templates.TemplateResponse(
        request,
        "help.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "sections": HELP_SECTIONS[lang],
        },
    )


@router.get("/")
def index(request: Request, lang: str | None = Query(default=None)):
    user = current_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    current = lang_from_request(request, lang)
    db = request.app.state.db
    today = local_today(user["timezone"])
    weeks = user["forecast_weeks"]
    with db.connect() as conn:
        run_for_user(conn, user["id"], today)
        balance_value = balance(conn, user["id"])
        debited = debited_today(conn, user["id"], today)
        start = today + timedelta(days=1) if debited else today
        averages = income_averages(conn, user["id"], today)
        entries, _ = build_forecast(conn, user["id"], balance_value, start, weeks, averages)
        upcoming = next_payment(conn, user["id"], start)

    upcoming_total = upcoming[2] if upcoming else None
    state = state_for(balance_value, upcoming_total)
    response = templates.TemplateResponse(
        request,
        "index.html",
        {
            "lang": current,
            "user": user,
            "t": lambda key: translate(current, key),
            "version": APP_VERSION,
            "balance_value": balance_value,
            "state": state,
            "entries": entries,
        },
    )
    if lang and lang != request.cookies.get("lang"):
        response.set_cookie("lang", current, max_age=3600 * 365, samesite="lax")
    return response


@router.get("/lang/{code}")
def set_lang(code: str):
    return RedirectResponse(f"/?lang={code}", status_code=303)


@router.get("/offline")
def offline(request: Request):
    lang = lang_from_request(request, None)
    return templates.TemplateResponse(
        request,
        "offline.html",
        {
            "lang": lang,
            "user": None,
            "t": lambda key: translate(lang, key),
        },
    )


@router.get("/healthz")
def healthz():
    return {"status": "ok"}
