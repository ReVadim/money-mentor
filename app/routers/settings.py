from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..clock import local_today
from ..config import TZ_CHOICES
from ..deps import lang_from_request, require_user
from ..i18n import SUPPORTED_LANGUAGES, translate
from ..security import hash_password, verify_password
from ..themes import THEMES, valid_day_window, valid_time
from .templates import DATE_FORMATS, templates

router = APIRouter()

SESSION_YEAR = 365 * 24 * 3600

ERR_KEYS = {
    "invalid": "settings.error_invalid",
    "pw_current": "settings.error_wrong_current",
    "pw_short": "auth.error_short_password",
    "pw_mismatch": "settings.error_mismatch",
}


def _lang(request: Request) -> str:
    return lang_from_request(request, None)


def _is_demo(request: Request, user) -> bool:
    demo_login = request.app.state.settings.demo_login
    return bool(demo_login) and user["login"] == demo_login


def _ctx(request: Request, lang: str, user, extra: dict) -> dict:
    return {
        "lang": lang,
        "user": user,
        "t": lambda key: translate(lang, key),
        **extra,
    }


@router.get("/settings")
def settings_tiles(request: Request, user=Depends(require_user), erased: str = ""):
    lang = _lang(request)
    return templates.TemplateResponse(
        request,
        "settings.html",
        _ctx(request, lang, user, {"erased": bool(erased), "is_demo": _is_demo(request, user)}),
    )


@router.get("/settings/profile")
def profile_form(request: Request, user=Depends(require_user), saved: str = "", err: str = ""):
    lang = _lang(request)
    error = translate(lang, ERR_KEYS[err]) if err in ERR_KEYS else None
    return templates.TemplateResponse(
        request,
        "settings_profile.html",
        _ctx(
            request,
            lang,
            user,
            {
                "tz_choices": TZ_CHOICES,
                "languages": SUPPORTED_LANGUAGES,
                "date_formats": DATE_FORMATS,
                "today": local_today(user["timezone"]),
                "saved": saved,
                "error": error,
            },
        ),
    )


@router.post("/settings/profile")
def update_profile(
    request: Request,
    user=Depends(require_user),
    forecast_weeks: str = Form(""),
    language: str = Form(""),
    timezone: str = Form(""),
    theme: str = Form(""),
    theme_day_from: str = Form(""),
    theme_day_to: str = Form(""),
    date_format: str = Form(""),
):
    try:
        weeks = int(forecast_weeks)
    except (TypeError, ValueError):
        weeks = 0
    valid_weeks = weeks in (1, 2, 3, 4)
    valid_lang = language in SUPPORTED_LANGUAGES
    valid_tz = timezone in TZ_CHOICES
    theme = theme or user["theme"]
    theme_day_from = theme_day_from or user["theme_day_from"]
    theme_day_to = theme_day_to or user["theme_day_to"]
    valid_theme = theme in THEMES and valid_time(theme_day_from) and valid_time(theme_day_to)
    if theme == "auto" and not valid_day_window(theme_day_from, theme_day_to):
        valid_theme = False
    date_format = date_format or user["date_format"]
    valid_date_format = date_format in DATE_FORMATS
    if not (valid_weeks and valid_lang and valid_tz and valid_theme and valid_date_format):
        return RedirectResponse("/settings/profile?err=invalid", status_code=303)
    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE users SET forecast_weeks = ?, language = ?, timezone = ?,"
            " theme = ?, theme_day_from = ?, theme_day_to = ?, date_format = ? WHERE id = ?",
            (
                weeks,
                language,
                timezone,
                theme,
                theme_day_from,
                theme_day_to,
                date_format,
                user["id"],
            ),
        )
    response = RedirectResponse("/settings/profile?saved=1", status_code=303)
    response.set_cookie("lang", language, max_age=SESSION_YEAR, samesite="lax")
    return response


@router.get("/settings/password")
def password_form(request: Request, user=Depends(require_user), saved: str = "", err: str = ""):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    error = translate(lang, ERR_KEYS[err]) if err in ERR_KEYS else None
    return templates.TemplateResponse(
        request,
        "settings_password.html",
        _ctx(request, lang, user, {"saved": saved, "error": error}),
    )


def _render_initial_balance(request: Request, lang: str, user, value: str = "", error=None):
    return templates.TemplateResponse(
        request,
        "initial_balance.html",
        _ctx(request, lang, user, {"value": value, "error": error}),
    )


@router.get("/settings/initial-balance")
def initial_balance_form(request: Request, user=Depends(require_user)):
    if user["initial_balance"] is not None:
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    return _render_initial_balance(request, lang, user)


@router.post("/settings/initial-balance")
def set_initial_balance(
    request: Request,
    user=Depends(require_user),
    amount: str = Form(""),
):
    if user["initial_balance"] is not None:
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    raw = amount.strip().replace(" ", "")
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value is None or value < 0:
        return _render_initial_balance(
            request, lang, user, value=amount, error=translate(lang, "initial.error_amount")
        )
    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE users SET initial_balance = ? WHERE id = ? AND initial_balance IS NULL",
            (value, user["id"]),
        )
    return RedirectResponse("/", status_code=303)


@router.get("/settings/delete-account")
def delete_account_form(request: Request, user=Depends(require_user)):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    return templates.TemplateResponse(
        request,
        "delete_account.html",
        _ctx(request, lang, user, {"error": None}),
    )


@router.get("/settings/erase-all")
def erase_all_form(request: Request, user=Depends(require_user)):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    return templates.TemplateResponse(
        request, "erase_all.html", _ctx(request, lang, user, {})
    )


@router.post("/settings/erase-all")
def erase_all(request: Request, user=Depends(require_user)):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    with request.app.state.db.connect() as conn:
        conn.execute("DELETE FROM transactions WHERE user_id = ?", (user["id"],))
        conn.execute("DELETE FROM auto_incomes WHERE user_id = ?", (user["id"],))
        conn.execute("DELETE FROM fixed_payments WHERE user_id = ?", (user["id"],))
        conn.execute("DELETE FROM income_sources WHERE user_id = ?", (user["id"],))
        conn.execute(
            "UPDATE users SET initial_balance = NULL, forecast_weeks = 2, theme = 'light',"
            " theme_day_from = '07:00', theme_day_to = '21:30', date_format = 'dmy'"
            " WHERE id = ?",
            (user["id"],),
        )
    return RedirectResponse("/settings?erased=1", status_code=303)


@router.post("/settings/delete-account")
def delete_account(request: Request, user=Depends(require_user), confirm: str = Form("")):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    lang = _lang(request)
    word = "delete" if lang == "en" else "удалить"
    if confirm.strip().lower() != word:
        return templates.TemplateResponse(
            request,
            "delete_account.html",
            _ctx(request, lang, user, {"error": translate(lang, "settings.delete_word_error")}),
            status_code=400,
        )
    db = request.app.state.db
    with db.connect() as conn:
        conn.execute("UPDATE invite_codes SET used_by = NULL WHERE used_by = ?", (user["id"],))
        conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie("session")
    response.delete_cookie("lang")
    return response


@router.post("/settings/password")
def change_password(
    request: Request,
    user=Depends(require_user),
    current: str = Form(""),
    new: str = Form(""),
    confirm: str = Form(""),
):
    if _is_demo(request, user):
        return RedirectResponse("/settings", status_code=303)
    if not verify_password(current, user["password_hash"]):
        return RedirectResponse("/settings/password?err=pw_current", status_code=303)
    if len(new) < 6:
        return RedirectResponse("/settings/password?err=pw_short", status_code=303)
    if new != confirm:
        return RedirectResponse("/settings/password?err=pw_mismatch", status_code=303)
    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new), user["id"]),
        )
    return RedirectResponse("/settings/password?saved=pw", status_code=303)
