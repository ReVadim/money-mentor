import secrets

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..deps import lang_from_request, require_admin
from ..security import hash_password
from .templates import templates

router = APIRouter()


@router.get("/admin")
def admin_page(request: Request, user=Depends(require_admin)):
    lang = lang_from_request(request, None)
    from ..i18n import translate

    with request.app.state.db.connect() as conn:
        users = conn.execute("SELECT id, login, role, created_at FROM users ORDER BY id").fetchall()
        invites = conn.execute(
            "SELECT i.code, i.created_at, i.used_by, u2.login AS used_by_login "
            "FROM invite_codes i LEFT JOIN users u2 ON u2.id = i.used_by "
            "ORDER BY i.created_at DESC"
        ).fetchall()
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "lang": lang,
            "user": user,
            "t": lambda key: translate(lang, key),
            "users": users,
            "invites": invites,
            "created_code": request.query_params.get("created"),
            "error": request.query_params.get("err"),
            "saved": request.query_params.get("saved"),
        },
    )


@router.post("/admin/invites/create")
def create_invite(request: Request, user=Depends(require_admin)):
    code = secrets.token_hex(4)
    with request.app.state.db.connect() as conn:
        conn.execute(
            "INSERT INTO invite_codes (code, created_by) VALUES (?, ?)", (code, user["id"])
        )
    return RedirectResponse(f"/admin?created={code}", status_code=303)


@router.post("/admin/invites/{code}/revoke")
def revoke_invite(request: Request, code: str, user=Depends(require_admin)):
    with request.app.state.db.connect() as conn:
        conn.execute("DELETE FROM invite_codes WHERE code = ? AND used_by IS NULL", (code,))
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/users/{user_id}/reset")
def reset_user_password(
    request: Request, user_id: int, user=Depends(require_admin), password: str = Form("")
):
    if len(password) < 6:
        return RedirectResponse("/admin?err=pw_short", status_code=303)
    with request.app.state.db.connect() as conn:
        row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            return RedirectResponse("/admin", status_code=303)
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id)
        )
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    return RedirectResponse("/admin?saved=pw", status_code=303)
