CREATE TABLE IF NOT EXISTS phrase_book (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hinglish_phrase TEXT NOT NULL,
    english_phrase TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_phrase_book_category
ON phrase_book (category);
