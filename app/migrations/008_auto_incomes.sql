CREATE TABLE auto_incomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    amount INTEGER NOT NULL CHECK (amount > 0),
    income_source_id INTEGER REFERENCES income_sources(id) ON DELETE SET NULL,
    day_of_month INTEGER CHECK (day_of_month IS NULL OR (day_of_month >= 1 AND day_of_month <= 31)),
    weekdays TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_auto_incomes_user ON auto_incomes(user_id);

ALTER TABLE transactions ADD COLUMN auto_income_id INTEGER REFERENCES auto_incomes(id) ON DELETE SET NULL;
