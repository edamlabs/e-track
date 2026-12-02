"""providers/adapters/outbox/sqlite/bank: every statement the adapter runs — the outbox's whole SQL, in one place."""

from enum import StrEnum


class Statement(StrEnum):
    """Every statement the adapter runs: the outbox's whole SQL, in one place."""

    PRAGMAS = "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000;"
    SCHEMA = (
        "CREATE TABLE IF NOT EXISTS outbox (key TEXT PRIMARY KEY, item BLOB NOT NULL, state TEXT NOT NULL,"
        " attempts INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, due REAL NOT NULL, reason TEXT NOT NULL"
        " DEFAULT ''); CREATE INDEX IF NOT EXISTS outbox_due ON outbox (state, due);"
    )
    APPEND = (
        "INSERT INTO outbox (key, item, state, created, due) VALUES (?, ?, 'pending', ?, ?)"
        " ON CONFLICT (key) DO NOTHING"
    )
    CLAIM = (
        "UPDATE outbox SET due = ?, attempts = attempts + 1 WHERE key IN (SELECT key FROM outbox"
        " WHERE state = 'pending' AND due <= ? ORDER BY due LIMIT ?)"
        " RETURNING key, item, state, attempts, created, due, reason"
    )
    ACK = "DELETE FROM outbox WHERE key = ?"
    RELEASE = "UPDATE outbox SET due = ?, reason = ? WHERE key = ?"
    DEAD = "UPDATE outbox SET state = 'dead', reason = ? WHERE key = ?"
    OF = "SELECT key, item, state, attempts, created, due, reason FROM outbox WHERE key = ?"
    REQUEUE = (
        "UPDATE outbox SET state = 'pending', attempts = 0, created = ?, due = ?, reason = ''"
        " WHERE key = ? AND state = 'dead'"
    )
    REPORT = "SELECT state, count(*) FROM outbox GROUP BY state"
    HEALTH = "SELECT 1"
