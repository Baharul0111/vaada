-- Vaada work memory. Edges carry bi-temporal columns (valid_from, valid_to NULL = current, ingested_at).
CREATE TABLE IF NOT EXISTS person (
    person_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT,
    role TEXT,
    aliases TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS source (
    source_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('meeting','chat','email','jira','paste')),
    title TEXT NOT NULL,
    ref TEXT,
    occurred_at TEXT
);
CREATE TABLE IF NOT EXISTS task (
    task_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','blocked')),
    priority TEXT NOT NULL DEFAULT 'P2' CHECK (priority IN ('P0','P1','P2','P3')),
    due TEXT,
    effort_hours REAL,
    confidence REAL DEFAULT 1.0,
    needs_check INTEGER DEFAULT 0,
    check_reason TEXT,
    quote TEXT,
    owner_id TEXT,
    requester_id TEXT,
    jira_key TEXT,
    embedding BLOB,
    created_at TEXT,
    last_activity TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS task_fts USING fts5(task_id UNINDEXED, title, quote);
CREATE TABLE IF NOT EXISTS decision (
    decision_id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    topic TEXT,
    decided_at TEXT,
    quote TEXT,
    embedding BLOB
);
CREATE VIRTUAL TABLE IF NOT EXISTS decision_fts USING fts5(decision_id UNINDEXED, summary, quote);
CREATE TABLE IF NOT EXISTS jira_issue (
    issue_key TEXT PRIMARY KEY,
    summary TEXT,
    status TEXT,
    priority TEXT,
    assignee TEXT,
    assignee_email TEXT,
    due TEXT,
    updated_at TEXT,
    simulated INTEGER DEFAULT 0
);
-- one row per place a task was mentioned (the from_source edge with what that place claimed)
CREATE TABLE IF NOT EXISTS mention (
    mention_id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    quote TEXT,
    owner_name TEXT,
    due TEXT,
    status_hint TEXT,
    confidence REAL,
    occurred_at TEXT
);
CREATE TABLE IF NOT EXISTS edge (
    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
    src TEXT NOT NULL,
    dst TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('owns','requested','from_source','same_as','tracks','depends_on','decided','affects','participated')),
    quote TEXT,
    valid_from TEXT,
    valid_to TEXT,
    ingested_at TEXT
);
CREATE INDEX IF NOT EXISTS edge_src ON edge(src);
CREATE INDEX IF NOT EXISTS edge_dst ON edge(dst);
CREATE TABLE IF NOT EXISTS approval (
    approval_id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    title TEXT,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','skipped','done','simulated','failed')),
    mode TEXT NOT NULL CHECK (mode IN ('owner','sandbox')),
    session_id TEXT,
    created_at TEXT,
    result TEXT
);
CREATE TABLE IF NOT EXISTS notification (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('reminder','p0','followup','info','conflict')),
    text TEXT NOT NULL,
    task_id TEXT,
    created_at TEXT,
    read INTEGER DEFAULT 0,
    dedupe_key TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS ingested (
    ref TEXT PRIMARY KEY,
    ingested_at TEXT
);
