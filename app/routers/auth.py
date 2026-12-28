import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from .. import mailer, security
from ..deps import (
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    create_session,
    current_user,
    destroy_session,
    lang_from_request,
)
from ..i18n import translate
from ..manage import ensure_demo_user, reset_demo_user_settings, seed_demo_data, wipe_user_data
from .templates import templates

router = APIRouter()
LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

CODE_TTL = timedelta(minutes=15)
MAX_SENDS_PER_PENDING = 3
REG_MAX_PER_DAY = 10
CODE_MAX_ATTEMPTS = 5

DT_FMT = "%Y-%m-%d %H:%M:%S"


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


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _login_taken(conn, login: str) -> bool:
    return conn.execute("SELECT 1 FROM users WHERE login = ?", (login,)).fetchone() is not None


def _email_taken(conn, email: str) -> bool:
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is not None:
        return True
    row = conn.execute(
        "SELECT 1 FROM pending_registrations WHERE email = ?", (email,)
    ).fetchone()
    return row is not None


def _create_user(
    conn, settings, login: str, password_hash: str, lang: str, email: str | None
) -> int:
    cursor = conn.execute(
        "INSERT INTO users (login, password_hash, role, language, timezone, theme,"
        " date_format, email) VALUES (?, ?, 'user', ?, ?, 'light', 'dmy', ?)",
        (login, password_hash, lang, settings.timezone, email),
    )
    return cursor.lastrowid


@router.get("/login")
def login_form(request: Request):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    lang = lang_from_request(request, None)
    return render_auth(
        request,
        "login.html",
        lang,
        error=None,
        demo_enabled=bool(request.app.state.settings.demo_login),
    )


@router.post("/demo-login")
def demo_login(request: Request):
    settings = request.app.state.settings
    if not settings.demo_login:
        return RedirectResponse("/login", status_code=303)
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        user_id = ensure_demo_user(conn, settings)
        seeded = conn.execute(
            "SELECT COUNT(*) AS c FROM fixed_payments WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        if not seeded:
            wipe_user_data(conn, user_id)
            reset_demo_user_settings(conn, user_id)
            seed_demo_data(conn, user_id)
    token = create_session(request.app.state.db, user_id)
    response = RedirectResponse("/", status_code=303)
    _set_session_cookies(response, request, token, {"language": lang})
    return response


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
def register_form(request: Request, err: str = ""):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    lang = lang_from_request(request, None)
    error = translate(lang, f"auth.error_{err}") if err else None
    return render_auth(request, "register.html", lang, error=error)


@router.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    email: str = Form(""),
    invite: str = Form(""),
):
    lang = lang_from_request(request, None)
    db = request.app.state.db
    settings = request.app.state.settings
    username = username.strip()
    email = email.strip().lower()
    invite = invite.strip()

    error = None
    if not LOGIN_RE.match(username):
        error = "auth.error_bad_login"
    elif len(password) < 6:
        error = "auth.error_short_password"
    elif not invite and not EMAIL_RE.match(email):
        error = "auth.error_email_bad"
    if error:
        return render_auth(request, "register.html", lang, error=translate(lang, error))

    now = _utcnow()
    password_hash = security.hash_password(password)

    if invite:
        with db.connect() as conn:
            invite_row = conn.execute(
                "SELECT * FROM invite_codes WHERE code = ? AND used_by IS NULL", (invite,)
            ).fetchone()
            if invite_row is None:
                return render_auth(
                    request,
                    "register.html",
                    lang,
                    error=translate(lang, "auth.error_bad_invite"),
                )
            if _login_taken(conn, username):
                return render_auth(
                    request,
                    "register.html",
                    lang,
                    error=translate(lang, "auth.error_login_exists"),
                )
            user_id = _create_user(conn, settings, username, password_hash, lang, None)
            conn.execute(
                "UPDATE invite_codes SET used_by = ?, used_at = datetime('now') WHERE code = ?",
                (user_id, invite_row["code"]),
            )
        token = create_session(db, user_id)
        response = RedirectResponse("/", status_code=303)
        _set_session_cookies(response, request, token, {"language": lang})
        return response

    with db.connect() as conn:
        conn.execute(
            "DELETE FROM pending_registrations WHERE expires_at < ?",
            (now.strftime(DT_FMT),),
        )
        if _login_taken(conn, username):
            return render_auth(
                request,
                "register.html",
                lang,
                error=translate(lang, "auth.error_login_exists"),
            )
        if _email_taken(conn, email):
            return render_auth(
                request,
                "register.html",
                lang,
                error=translate(lang, "auth.error_email_exists"),
            )
        ip = _client_ip(request)
        regs_today = conn.execute(
            "SELECT COUNT(*) AS c FROM pending_registrations WHERE ip = ? AND created_at >= ?",
            (ip, (now - timedelta(days=1)).strftime(DT_FMT)),
        ).fetchone()["c"]
        if regs_today >= REG_MAX_PER_DAY:
            return render_auth(
                request,
                "register.html",
                lang,
                error=translate(lang, "auth.error_too_many_ip"),
            )
        code = str(secrets.randbelow(1_000_000)).zfill(6)
        conn.execute(
            "INSERT INTO pending_registrations"
            " (login, email, password_hash, code, expires_at, created_at, last_sent_at,"
            " sends, ip) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (
                username,
                email,
                password_hash,
                code,
                (now + CODE_TTL).strftime(DT_FMT),
                now.strftime(DT_FMT),
                now.strftime(DT_FMT),
                ip,
            ),
        )

    try:
        mailer.send_code(settings, email, code, lang)
    except mailer.MailError:
        with db.connect() as conn:
            conn.execute("DELETE FROM pending_registrations WHERE email = ?", (email,))
        return render_auth(
            request,
            "register.html",
            lang,
            error=translate(lang, "auth.error_send_fail"),
        )
    return RedirectResponse(f"/register/confirm?email={email}", status_code=303)


@router.get("/register/confirm")
def confirm_form(request: Request, email: str = "", resent: str = ""):
    if current_user(request):
        return RedirectResponse("/", status_code=303)
    lang = lang_from_request(request, None)
    with request.app.state.db.connect() as conn:
        pending = conn.execute(
            "SELECT 1 FROM pending_registrations WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    if pending is None:
        return RedirectResponse("/register", status_code=303)
    return render_auth(
        request,
        "confirm_email.html",
        lang,
        email=email.strip().lower(),
        resent=bool(resent),
        error=None,
    )


@router.post("/register/confirm")
def confirm(request: Request, email: str = Form(""), code: str = Form("")):
    lang = lang_from_request(request, None)
    db = request.app.state.db
    settings = request.app.state.settings
    email = email.strip().lower()
    code = code.strip()
    now = _utcnow()

    with db.connect() as conn:
        pending = conn.execute(
            "SELECT * FROM pending_registrations WHERE email = ?", (email,)
        ).fetchone()
        if pending is None:
            return RedirectResponse("/register", status_code=303)
        if pending["attempts"] >= CODE_MAX_ATTEMPTS:
            conn.execute("DELETE FROM pending_registrations WHERE id = ?", (pending["id"],))
            return RedirectResponse("/register?err=too_many_attempts", status_code=303)
        if pending["expires_at"] < now.strftime(DT_FMT):
            conn.execute("DELETE FROM pending_registrations WHERE id = ?", (pending["id"],))
            return RedirectResponse("/register?err=expired", status_code=303)
        if not secrets.compare_digest(code, pending["code"]):
            conn.execute(
                "UPDATE pending_registrations SET attempts = attempts + 1 WHERE id = ?",
                (pending["id"],),
            )
            return render_auth(
                request,
                "confirm_email.html",
                lang,
                email=email,
                resent=False,
                error=translate(lang, "auth.error_invalid_code"),
            )
        if _login_taken(conn, pending["login"]):
            conn.execute("DELETE FROM pending_registrations WHERE id = ?", (pending["id"],))
            return RedirectResponse("/register?err=login_exists", status_code=303)
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is not None:
            conn.execute("DELETE FROM pending_registrations WHERE id = ?", (pending["id"],))
            return RedirectResponse("/register?err=email_exists", status_code=303)
        user_id = _create_user(
            conn, settings, pending["login"], pending["password_hash"], lang, email
        )
        conn.execute("DELETE FROM pending_registrations WHERE id = ?", (pending["id"],))

    token = create_session(db, user_id)
    response = RedirectResponse("/", status_code=303)
    _set_session_cookies(response, request, token, {"language": lang})
    return response


@router.post("/register/resend")
def resend(request: Request, email: str = Form("")):
    lang = lang_from_request(request, None)
    settings = request.app.state.settings
    email = email.strip().lower()
    now = _utcnow()

    with request.app.state.db.connect() as conn:
        pending = conn.execute(
            "SELECT * FROM pending_registrations WHERE email = ?", (email,)
        ).fetchone()
        if pending is None:
            return RedirectResponse("/register", status_code=303)
        if pending["sends"] >= MAX_SENDS_PER_PENDING:
            return render_auth(
                request,
                "confirm_email.html",
                lang,
                email=email,
                resent=False,
                error=translate(lang, "auth.error_too_many_codes"),
            )
        code = str(secrets.randbelow(1_000_000)).zfill(6)
        conn.execute(
            "UPDATE pending_registrations SET code = ?, expires_at = ?, last_sent_at = ?,"
            " sends = sends + 1 WHERE id = ?",
            (code, (now + CODE_TTL).strftime(DT_FMT), now.strftime(DT_FMT), pending["id"]),
        )

    try:
        mailer.send_code(settings, email, code, lang)
    except mailer.MailError:
        return render_auth(
            request,
            "confirm_email.html",
            lang,
            email=email,
            resent=False,
            error=translate(lang, "auth.error_send_fail"),
        )
    return RedirectResponse(f"/register/confirm?email={email}&resent=1", status_code=303)


@router.post("/logout")
def logout(request: Request):
    destroy_session(request.app.state.db, request.cookies.get(SESSION_COOKIE))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE)
    response.headers["Clear-Site-Data"] = '"cache"'
    return response
