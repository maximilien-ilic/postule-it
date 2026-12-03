"""SQLite : cibles (offres / candidatures spontanées), messages, réponses, historique."""
import json
import sqlite3
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS targets (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                -- offer | spontaneous | person (message LinkedIn)
  company TEXT NOT NULL,
  contact_name TEXT DEFAULT '',
  contact_email TEXT DEFAULT '',
  contact_role TEXT DEFAULT '',      -- ex : CTO, RSSI, Head of Engineering
  linkedin_url TEXT DEFAULT '',
  title TEXT DEFAULT '',
  url TEXT DEFAULT '',
  description TEXT DEFAULT '',
  hook TEXT DEFAULT '',              -- TA raison personnelle de viser cette boîte (le plus important)
  location TEXT DEFAULT '',
  source TEXT DEFAULT 'manual',
  status TEXT NOT NULL DEFAULT 'new',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(company, contact_email, url)
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY,
  target_id INTEGER NOT NULL REFERENCES targets(id),
  step INTEGER NOT NULL,             -- 0 = premier mail, 1 = relance 1, ...
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  score INTEGER,
  review TEXT DEFAULT '{}',          -- JSON du relecteur
  status TEXT NOT NULL DEFAULT 'draft', -- draft | approved | sent | failed | skipped
  message_id TEXT DEFAULT '',
  error TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  sent_at TEXT
);
CREATE TABLE IF NOT EXISTS replies (
  id INTEGER PRIMARY KEY,
  target_id INTEGER REFERENCES targets(id),
  uid TEXT UNIQUE,
  sender TEXT,
  subject TEXT,
  snippet TEXT,
  category TEXT,                     -- interview | positive | rejection | auto_reply | bounce | other
  received_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  target_id INTEGER,
  type TEXT NOT NULL,
  detail TEXT DEFAULT '',
  at TEXT NOT NULL
);
"""

# Colonnes du board, dans l'ordre
STATUSES = [
    "new",          # importé, pas encore rédigé
    "to_review",    # brouillon prêt, attend ta validation
    "queued",       # validé, en file d'envoi
    "manual",       # pas d'email : postuler sur le site (lettre générée)
    "sent",         # envoyé, en attente de réponse
    "followed_up",  # relancé
    "replied",      # réponse reçue (à traiter)
    "interview",    # entretien
    "rejected",     # refus
    "no_response",  # plus de relance prévue, rien reçu
    "archived",
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(targets)")}
    for col in ("contact_role", "linkedin_url"):  # migration des bases créées avant
        if col not in cols:
            conn.execute(f"ALTER TABLE targets ADD COLUMN {col} TEXT DEFAULT ''")
    return conn


def log(conn, target_id, type_, detail=""):
    conn.execute(
        "INSERT INTO events(target_id, type, detail, at) VALUES (?,?,?,?)",
        (target_id, type_, detail, now()),
    )


def set_status(conn, target_id, status, detail=""):
    conn.execute("UPDATE targets SET status=?, updated_at=? WHERE id=?", (status, now(), target_id))
    log(conn, target_id, f"status:{status}", detail)


def add_target(conn, **t) -> int | None:
    t.setdefault("kind", "offer" if t.get("url") or t.get("title") else "spontaneous")
    cols = ["kind", "company", "contact_name", "contact_email", "contact_role", "linkedin_url",
            "title", "url", "description", "hook", "location", "source"]
    vals = [(t.get(c) or "").strip() for c in cols]
    try:
        cur = conn.execute(
            f"INSERT INTO targets({','.join(cols)}, status, created_at, updated_at) "
            f"VALUES ({','.join('?' * len(cols))}, 'new', ?, ?)",
            (*vals, now(), now()),
        )
    except sqlite3.IntegrityError:
        return None
    log(conn, cur.lastrowid, "created", t.get("source", "manual"))
    return cur.lastrowid


def save_message(conn, target_id, step, draft: dict, review: dict) -> int:
    cur = conn.execute(
        "INSERT INTO messages(target_id, step, subject, body, score, review, created_at) VALUES (?,?,?,?,?,?,?)",
        (target_id, step, draft["subject"], draft["body"], review.get("score"),
         json.dumps(review, ensure_ascii=False), now()),
    )
    return cur.lastrowid
