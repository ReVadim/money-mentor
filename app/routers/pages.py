import calendar as pycalendar
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse

from ..clock import local_today
from ..config import APP_VERSION
from ..debits import debited_today, run_for_user
from ..deps import current_user, lang_from_request, require_user
from ..forecast import build_forecast, group_by_day, income_averages
from ..i18n import HELP_SECTIONS, translate
from ..indicators import state_for
from ..ledger import balance
from ..schedule import next_payment
from .templates import EN_MONTHS_FULL, RU_MONTHS_FULL, templates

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

    day_groups = group_by_day(entries)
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
            "day_groups": day_groups,
            "today": today,
        },
    )
    if lang and lang != request.cookies.get("lang"):
        response.set_cookie("lang", current, max_age=3600 * 365, samesite="lax")
    return response


@router.get("/lang/{code}")
def set_lang(code: str):
    return RedirectResponse(f"/?lang={code}", status_code=303)


@router.get("/calendar")
def calendar_page(request: Request):
    user = current_user(request)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    lang = lang_from_request(request, None)
    today = local_today(user["timezone"])
    first_weekday, days_count = pycalendar.monthrange(today.year, today.month)
    cells = [None] * first_weekday + list(range(1, days_count + 1))
    while len(cells) % 7:
        cells.append(None)
    weeks = [cells[i : i + 7] for i in range(0, len(cells), 7)]
    month_name = (EN_MONTHS_FULL if lang == "en" else RU_MONTHS_FULL)[today.month - 1]
    return templates.TemplateResponse(
        request,
        "calendar.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "today": today,
            "weeks": weeks,
            "month_name": month_name,
        },
    )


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


@router.get("/history")
def history_page(
    request: Request,
    user=Depends(require_user),
    date_from: str = Query(default="", alias="from"),
    date_to: str = Query(default="", alias="to"),
):
    request.state.user = user
    lang = lang_from_request(request, None)
    today = local_today(user["timezone"])
    default_from = today - timedelta(days=29)
    try:
        date_from_parsed = date.fromisoformat(date_from) if date_from else default_from
    except ValueError:
        date_from_parsed = default_from
    try:
        date_to_parsed = date.fromisoformat(date_to) if date_to else today
    except ValueError:
        date_to_parsed = today
    if date_from_parsed > date_to_parsed:
        date_from_parsed, date_to_parsed = date_to_parsed, date_from_parsed
    with request.app.state.db.connect() as conn:
        rows = conn.execute(
            "SELECT t.*, s.icon AS source_icon, s.short_name AS source_short "
            "FROM transactions t LEFT JOIN income_sources s ON s.id = t.income_source_id "
            "WHERE t.user_id = ? AND t.occurred_on >= ? AND t.occurred_on <= ? "
            "ORDER BY t.occurred_on DESC, t.id DESC LIMIT 500",
            (user["id"], date_from_parsed.isoformat(), date_to_parsed.isoformat()),
        ).fetchall()
    items = []
    for row in rows:
        kind = "auto" if row["auto_income_id"] else row["type"]
        items.append({**dict(row), "kind": kind, "on": date.fromisoformat(row["occurred_on"])})
    return templates.TemplateResponse(
        request,
        "history.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "items": items,
            "date_from": date_from_parsed.isoformat(),
            "date_to": date_to_parsed.isoformat(),
        },
    )


@router.get("/healthz")
def healthz():
    return {"status": "ok"}
