CREATE TABLE IF NOT EXISTS site_faqs (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    href TEXT,
    show_in_chat BOOLEAN NOT NULL DEFAULT FALSE,
    action TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
