CUSTOM_ICONS = {
    "card_green": (
        '<svg viewBox="0 0 24 24" width="1em" height="1em" aria-hidden="true" '
        'style="vertical-align: -0.15em">'
        '<rect x="2" y="5" width="20" height="14" rx="3" fill="#16a34a"/>'
        '<rect x="2" y="8.5" width="20" height="3" fill="#052e16"/>'
        '<rect x="5" y="14" width="6" height="2" rx="1" fill="#bbf7d0"/>'
        "</svg>"
    ),
}
ICON_CHOICES = (
    "💳",
    "card_green",
    "🚕",
    "🏦",
    "💼",
    "🏠",
    "📈",
    "💰",
    "🎁",
    "🧾",
    "💵",
    "🪙",
)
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
