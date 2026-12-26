import re
import sqlite3

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from .. import security
from ..deps import (
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    create_session,
    current_user,
    destroy_session,
    lang_from_request,
)
from ..i18n import translate
from .templates import templates

router = APIRouter()
LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")


def render_auth(request: Request, template: str, lang: str, status_code: int = 200, **ctx):
    ctx.setdefault("t", lambda key: translate(lang, key))
    ctx.setdefault("lang", lang)
    return templates.TemplateResponse(request, template, ctx, status_code=status_code)


def _set_session_cookies(response: RedirectResponse, request: Request, token: str, user) -> None:
    settings = request.app.state.settings
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    response.set_cookie("lang", user["language"], max_age=SESSION_MAX_AGE, samesite="lax")


def _safe_next(target: str) -> str:
    if target.startswith("/") and not target.startswith("//"):
        return target
    return "/"


@router.get("/login")
def login_form(request: Request):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    lang = lang_from_request(request, None)
    return render_auth(request, "login.html", lang, error=None)


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next_url: str = Form("/", alias="next"),
):
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE login = ?", (username.strip(),)).fetchone()
    if user is None or not security.verify_password(password, user["password_hash"]):
        return render_auth(
            request,
            "login.html",
            lang,
            error=translate(lang, "auth.error_invalid"),
            next_url=next_url,
        )
    token = create_session(request.app.state.db, user["id"])
    response = RedirectResponse(_safe_next(next_url), status_code=303)
    _set_session_cookies(response, request, token, user)
    return response


@router.get("/register")
def register_form(request: Request):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        has_users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] > 0
    return render_auth(request, "register.html", lang, is_first=not has_users, error=None)


@router.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    invite: str = Form(""),
):
    lang = lang_from_request(request, None)
    db = request.app.state.db
    with db.connect() as conn:
        has_users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] > 0
    username = username.strip()
    error = None
    if not LOGIN_RE.match(username):
        error = "auth.error_bad_login"
    elif len(password) < 6:
        error = "auth.error_short_password"
    if error:
        return render_auth(
            request,
            "register.html",
            lang,
            error=translate(lang, error),
            is_first=not has_users,
        )

    with db.connect() as conn:
        invite_row = None
        if has_users:
            invite_row = conn.execute(
                "SELECT * FROM invite_codes WHERE code = ? AND used_by IS NULL", (invite.strip(),)
            ).fetchone()
            if invite_row is None:
                return render_auth(
                    request,
                    "register.html",
                    lang,
                    error=translate(lang, "auth.error_bad_invite"),
                    is_first=True,
                )
        settings = request.app.state.settings
        try:
            cursor = conn.execute(
                "INSERT INTO users (login, password_hash, role, language, timezone, theme,"
                " date_format) VALUES (?, ?, ?, ?, ?, 'light', 'dmy')",
                (
                    username,
                    security.hash_password(password),
                    "admin" if not has_users else "user",
                    lang,
                    settings.timezone,
                ),
            )
        except sqlite3.IntegrityError:
            return render_auth(
                request,
                "register.html",
                lang,
                error=translate(lang, "auth.error_login_exists"),
                is_first=not has_users,
            )
        user_id = cursor.lastrowid
        if invite_row is not None:
            conn.execute(
                "UPDATE invite_codes SET used_by = ?, used_at = datetime('now') WHERE code = ?",
                (user_id, invite_row["code"]),
            )
    token = create_session(db, user_id)
    response = RedirectResponse("/", status_code=303)
    _set_session_cookies(response, request, token, {"language": lang})
    return response


@router.post("/logout")
def logout(request: Request):
    destroy_session(request.app.state.db, request.cookies.get(SESSION_COOKIE))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE)
    response.headers["Clear-Site-Data"] = '"cache"'
    return response
