from datetime import timedelta

from fastapi import APIRouter, Depends, Request

from ..clock import local_today
from ..debits import debited_today
from ..deps import lang_from_request, require_user
from ..forecast import (
    build_forecast,
    forecast_income,
    gauge_health,
    income_averages,
    period_days,
    scheduled_incomes,
)
from ..i18n import translate
from ..ledger import balance
from .templates import templates

router = APIRouter()


@router.get("/forecast")
def forecast_page(request: Request, user=Depends(require_user)):
    lang = lang_from_request(request, None)
    db = request.app.state.db
    today = local_today(user["timezone"])
    weeks = user["forecast_weeks"]
    days = period_days(weeks)
    with db.connect() as conn:
        balance_value = balance(conn, user["id"])
        debited = debited_today(conn, user["id"], today)
        start = today + timedelta(days=1) if debited else today
        averages = income_averages(conn, user["id"], today)
        scheduled = scheduled_incomes(conn, user["id"], start, days)
        entries, end_balance = build_forecast(
            conn, user["id"], balance_value, start, weeks, averages, scheduled
        )
    health = gauge_health(balance_value, entries, averages, start, days, scheduled)
    angle = None if health is None else -90 + 1.8 * health
    response = templates.TemplateResponse(
        request,
        "forecast.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "weeks": weeks,
            "health": health,
            "angle": angle,
            "entries": entries,
            "end_balance": end_balance,
            "income_expected": forecast_income(averages, start, days, scheduled),
            "debits_total": sum(entry["amount"] for entry in entries),
            "has_stats": averages is not None,
        },
    )
    return response
