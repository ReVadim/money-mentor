CREATE TABLE income_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    short_name TEXT NOT NULL,
    icon TEXT NOT NULL DEFAULT '💳',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_sources_user ON income_sources(user_id);

ALTER TABLE transactions ADD COLUMN income_source_id INTEGER REFERENCES income_sources(id) ON DELETE SET NULL;
