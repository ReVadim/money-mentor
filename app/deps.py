import secrets

from fastapi import Depends, HTTPException, Request

SESSION_COOKIE = "session"
SESSION_MAX_AGE = 365 * 24 * 3600


def create_session(db, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with db.connect() as conn:
        conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user_id))
    return token


def destroy_session(db, token: str | None) -> None:
    if not token:
        return
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def current_user(request: Request):
    cached = getattr(request.state, "user", None)
    if cached is not None:
        return cached
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    with request.app.state.db.connect() as conn:
        user = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?",
            (token,),
        ).fetchone()
    if user is not None:
        request.state.user = user
    return user


def require_user(request: Request):
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def require_admin(user=Depends(require_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=303, headers={"Location": "/"})
    return user


def lang_from_request(request: Request, query_lang: str | None) -> str:
    from .i18n import normalize

    settings = request.app.state.settings
    return normalize(query_lang or request.cookies.get("lang") or settings.default_lang)
