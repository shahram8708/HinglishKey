CREATE TABLE IF NOT EXISTS schema_migrations (
    migration_name TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS translations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hinglish_text TEXT NOT NULL,
    english_text TEXT NOT NULL,
    source_app TEXT,
    source_window_title TEXT,
    confidence_score REAL DEFAULT 0.0,
    engine_used TEXT DEFAULT 'google',
    latency_ms INTEGER DEFAULT 0,
    is_starred INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_translations_created_at
ON translations (created_at);

CREATE INDEX IF NOT EXISTS idx_translations_is_starred
ON translations (is_starred);

CREATE TABLE IF NOT EXISTS translation_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hinglish_key TEXT NOT NULL UNIQUE,
    english_value TEXT NOT NULL,
    hit_count INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    last_used_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_translation_cache_hinglish_key
ON translation_cache (hinglish_key);

CREATE INDEX IF NOT EXISTS idx_translation_cache_expires_at
ON translation_cache (expires_at);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS error_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    error_type TEXT NOT NULL,
    error_message TEXT NOT NULL,
    stack_trace TEXT,
    context TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_error_log_created_at
ON error_log (created_at);
