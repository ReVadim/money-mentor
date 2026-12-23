from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..deps import lang_from_request, require_user
from ..i18n import translate
from .templates import templates

router = APIRouter()


def _parse_amount(raw: str):
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def _parse_day(raw: str):
    try:
        value = int(raw.strip())
    except (TypeError, ValueError):
        return None
    return value if 1 <= value <= 31 else None


def _error_redirect(target: str, parsed_day, parsed_amount) -> RedirectResponse:
    code = "day" if parsed_day is None else "amount"
    return RedirectResponse(f"{target}?err={code}", status_code=303)


@router.get("/payments")
def list_payments(request: Request, err: str = "", user=Depends(require_user)):
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM fixed_payments WHERE user_id = ? ORDER BY day, id",
                (user["id"],),
            ).fetchall()
        ]
    return templates.TemplateResponse(
        request,
        "payments.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "rows": rows,
            "month_total": sum(r["amount"] for r in rows),
            "error": translate(lang, f"payments.error_{err}") if err in ("day", "amount") else None,
        },
    )


@router.post("/payments")
def create_payment(
    request: Request,
    user=Depends(require_user),
    day: str = Form(""),
    amount: str = Form(""),
    name: str = Form(""),
):
    parsed_day = _parse_day(day)
    parsed_amount = _parse_amount(amount)
    if parsed_day is None or parsed_amount is None:
        return _error_redirect("/payments", parsed_day, parsed_amount)

    with request.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO fixed_payments (user_id, day, amount, name) VALUES (?, ?, ?, ?)",
            (user["id"], parsed_day, parsed_amount, name.strip()),
        )
    return RedirectResponse("/payments", status_code=303)


@router.get("/payments/{payment_id}/edit")
def edit_payment_form(request: Request, payment_id: int, err: str = "", user=Depends(require_user)):
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM fixed_payments WHERE id = ? AND user_id = ?",
            (payment_id, user["id"]),
        ).fetchone()
    if row is None:
        return RedirectResponse("/payments", status_code=303)
    return templates.TemplateResponse(
        request,
        "payment_edit.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "row": dict(row),
            "error": translate(lang, f"payments.error_{err}") if err in ("day", "amount") else None,
        },
    )


@router.post("/payments/{payment_id}/edit")
def update_payment(
    request: Request,
    payment_id: int,
    user=Depends(require_user),
    day: str = Form(""),
    amount: str = Form(""),
    name: str = Form(""),
):
    parsed_day = _parse_day(day)
    parsed_amount = _parse_amount(amount)
    if parsed_day is None or parsed_amount is None:
        return _error_redirect(f"/payments/{payment_id}/edit", parsed_day, parsed_amount)

    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE fixed_payments SET day = ?, amount = ?, name = ? WHERE id = ? AND user_id = ?",
            (parsed_day, parsed_amount, name.strip(), payment_id, user["id"]),
        )
    return RedirectResponse("/payments", status_code=303)


@router.post("/payments/{payment_id}/delete")
def delete_payment(request: Request, payment_id: int, user=Depends(require_user)):
    with request.app.state.db.connect() as conn:
        conn.execute(
            "DELETE FROM fixed_payments WHERE id = ? AND user_id = ?",
            (payment_id, user["id"]),
        )
    return RedirectResponse("/payments", status_code=303)
