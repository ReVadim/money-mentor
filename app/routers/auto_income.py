from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..auto_income import schedule_label
from ..deps import lang_from_request, require_user
from ..i18n import translate
from ..sources import list_sources
from .templates import templates

router = APIRouter()


def _parse_amount(raw: str):
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def _parse_weekdays(values) -> set[int]:
    result: set[int] = set()
    for raw in values:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        if 0 <= value <= 6:
            result.add(value)
    return result


def _parse_schedule(mode: str, day: str, weekdays):
    if mode == "month":
        try:
            dom = int(day.strip())
        except (TypeError, ValueError):
            return None
        return dom if 1 <= dom <= 31 else None
    if mode == "week":
        picked = sorted(_parse_weekdays(weekdays))
        return ",".join(str(d) for d in picked) if picked else None
    return None


def _get_income(conn, user_id: int, income_id: int):
    return conn.execute(
        "SELECT * FROM auto_incomes WHERE id = ? AND user_id = ?",
        (income_id, user_id),
    ).fetchone()


def _render_form(request: Request, template: str, lang: str, user, extra: dict):
    with request.app.state.db.connect() as conn:
        sources = list_sources(conn, user["id"])
    return templates.TemplateResponse(
        request,
        template,
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "sources": sources,
            **extra,
        },
    )


def _error(lang: str, err: str):
    keys = {
        "amount": "auto_income.error_amount",
        "day": "auto_income.error_day",
        "weekdays": "auto_income.error_weekdays",
    }
    return translate(lang, keys[err]) if err in keys else None


@router.get("/auto-income")
def list_page(request: Request, err: str = "", user=Depends(require_user)):
    request.state.user = user
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        rows = [
            {**dict(r), "schedule": schedule_label(r, lang)}
            for r in conn.execute(
                "SELECT * FROM auto_incomes WHERE user_id = ? ORDER BY id", (user["id"],)
            ).fetchall()
        ]
    return _render_form(
        request,
        "auto_income.html",
        lang,
        user,
        {"rows": rows, "error": _error(lang, err), "values": {}},
    )


@router.post("/auto-income")
def create(
    request: Request,
    user=Depends(require_user),
    name: str = Form(""),
    amount: str = Form(""),
    source_id: str = Form(""),
    schedule_mode: str = Form("month"),
    day: str = Form(""),
    weekdays: list[str] = Form([]),
):
    request.state.user = user
    parsed_amount = _parse_amount(amount)
    parsed_schedule = _parse_schedule(schedule_mode, day, weekdays)
    if parsed_amount is None:
        return RedirectResponse("/auto-income?err=amount", status_code=303)
    if parsed_schedule is None:
        code = "day" if schedule_mode == "month" else "weekdays"
        return RedirectResponse(f"/auto-income?err={code}", status_code=303)
    try:
        sid = int(source_id)
    except (TypeError, ValueError):
        sid = None
    dom = parsed_schedule if schedule_mode == "month" else None
    wd = parsed_schedule if schedule_mode == "week" else ""
    with request.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO auto_incomes (user_id, name, amount, income_source_id,"
            " day_of_month, weekdays) VALUES (?, ?, ?, ?, ?, ?)",
            (user["id"], name.strip(), parsed_amount, sid, dom, wd),
        )
    return RedirectResponse("/auto-income", status_code=303)


@router.get("/auto-income/{income_id}/edit")
def edit_form(request: Request, income_id: int, err: str = "", user=Depends(require_user)):
    request.state.user = user
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        row = _get_income(conn, user["id"], income_id)
    if row is None:
        return RedirectResponse("/auto-income", status_code=303)
    return _render_form(
        request,
        "auto_income_edit.html",
        lang,
        user,
        {"row": dict(row), "error": _error(lang, err)},
    )


@router.post("/auto-income/{income_id}/edit")
def update(
    request: Request,
    income_id: int,
    user=Depends(require_user),
    name: str = Form(""),
    amount: str = Form(""),
    source_id: str = Form(""),
    schedule_mode: str = Form("month"),
    day: str = Form(""),
    weekdays: list[str] = Form([]),
):
    request.state.user = user
    parsed_amount = _parse_amount(amount)
    parsed_schedule = _parse_schedule(schedule_mode, day, weekdays)
    if parsed_amount is None:
        return RedirectResponse(f"/auto-income/{income_id}/edit?err=amount", status_code=303)
    if parsed_schedule is None:
        code = "day" if schedule_mode == "month" else "weekdays"
        return RedirectResponse(f"/auto-income/{income_id}/edit?err={code}", status_code=303)
    try:
        sid = int(source_id)
    except (TypeError, ValueError):
        sid = None
    dom = parsed_schedule if schedule_mode == "month" else None
    wd = parsed_schedule if schedule_mode == "week" else ""
    with request.app.state.db.connect() as conn:
        if _get_income(conn, user["id"], income_id) is None:
            return RedirectResponse("/auto-income", status_code=303)
        conn.execute(
            "UPDATE auto_incomes SET name = ?, amount = ?, income_source_id = ?,"
            " day_of_month = ?, weekdays = ? WHERE id = ? AND user_id = ?",
            (name.strip(), parsed_amount, sid, dom, wd, income_id, user["id"]),
        )
    return RedirectResponse("/auto-income", status_code=303)


@router.post("/auto-income/{income_id}/delete")
def delete(request: Request, income_id: int, user=Depends(require_user)):
    with request.app.state.db.connect() as conn:
        conn.execute(
            "DELETE FROM auto_incomes WHERE id = ? AND user_id = ?",
            (income_id, user["id"]),
        )
    return RedirectResponse("/auto-income", status_code=303)
