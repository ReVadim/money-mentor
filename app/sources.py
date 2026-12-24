ICON_CHOICES = ("💳", "🏦", "💼", "🏠", "📈", "💰", "🎁", "🧾", "💵", "🪙")
SHORT_MAX = 12
NAME_MAX = 40


def list_sources(conn, user_id: int):
    return conn.execute(
        "SELECT * FROM income_sources WHERE user_id = ? ORDER BY id",
        (user_id,),
    ).fetchall()


def get_source(conn, user_id: int, source_id: int):
    return conn.execute(
        "SELECT * FROM income_sources WHERE id = ? AND user_id = ?",
        (source_id, user_id),
    ).fetchone()


def create_source(conn, user_id: int, short_name: str, name: str = "", icon: str = "💳") -> int:
    cursor = conn.execute(
        "INSERT INTO income_sources (user_id, name, short_name, icon) VALUES (?, ?, ?, ?)",
        (user_id, name, short_name, icon if icon in ICON_CHOICES else "💳"),
    )
    return cursor.lastrowid


def delete_source(conn, user_id: int, source_id: int) -> bool:
    cursor = conn.execute(
        "DELETE FROM income_sources WHERE id = ? AND user_id = ?",
        (source_id, user_id),
    )
    return cursor.rowcount > 0
