from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..config import TZ_CHOICES
from ..deps import lang_from_request, require_user
from ..i18n import SUPPORTED_LANGUAGES, translate
from ..security import hash_password, verify_password
from ..themes import THEMES, valid_time
from .templates import templates

router = APIRouter()

SESSION_YEAR = 365 * 24 * 3600

ERR_KEYS = {
    "invalid": "settings.error_invalid",
    "pw_current": "settings.error_wrong_current",
    "pw_short": "auth.error_short_password",
    "pw_mismatch": "settings.error_mismatch",
}


def _render(request: Request, lang: str, user, saved: str | None, error: str | None):
    return templates.TemplateResponse(
        request,
        "settings.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "tz_choices": TZ_CHOICES,
            "languages": SUPPORTED_LANGUAGES,
            "saved": saved,
            "error": error,
        },
    )


@router.get("/settings")
def settings_form(request: Request, user=Depends(require_user), saved: str = "", err: str = ""):
    lang = lang_from_request(request, None)
    error = translate(lang, ERR_KEYS[err]) if err in ERR_KEYS else None
    return _render(request, lang, user, saved or None, error)


@router.post("/settings")
def update_settings(
    request: Request,
    user=Depends(require_user),
    forecast_weeks: str = Form(""),
    language: str = Form(""),
    timezone: str = Form(""),
    theme: str = Form(""),
    theme_day_from: str = Form(""),
    theme_day_to: str = Form(""),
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
    if not (valid_weeks and valid_lang and valid_tz and valid_theme):
        return RedirectResponse("/settings?err=invalid", status_code=303)
    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE users SET forecast_weeks = ?, language = ?, timezone = ?,"
            " theme = ?, theme_day_from = ?, theme_day_to = ? WHERE id = ?",
            (weeks, language, timezone, theme, theme_day_from, theme_day_to, user["id"]),
        )
    response = RedirectResponse("/settings?saved=1", status_code=303)
    response.set_cookie("lang", language, max_age=SESSION_YEAR, samesite="lax")
    return response


@router.post("/settings/password")
def change_password(
    request: Request,
    user=Depends(require_user),
    current: str = Form(""),
    new: str = Form(""),
    confirm: str = Form(""),
):
    if not verify_password(current, user["password_hash"]):
        return RedirectResponse("/settings?err=pw_current", status_code=303)
    if len(new) < 6:
        return RedirectResponse("/settings?err=pw_short", status_code=303)
    if new != confirm:
        return RedirectResponse("/settings?err=pw_mismatch", status_code=303)
    with request.app.state.db.connect() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new), user["id"]),
        )
    return RedirectResponse("/settings?saved=pw", status_code=303)
