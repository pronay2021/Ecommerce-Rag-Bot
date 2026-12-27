import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone

from app.config import SESSIONS_DB, MAX_HISTORY_MESSAGES


def _connect() -> sqlite3.Connection:
    """Opens the database and creates the tables on first use."""
    conn = sqlite3.connect(SESSIONS_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS sessions ("
        "session_id TEXT PRIMARY KEY, email TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS messages ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions, "
        "role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id)")
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_session(email: str) -> str:
    """Creates a new session for the given email and returns its session_id."""
    session_id = str(uuid.uuid4())
    # closing() closes the connection; the inner `conn` commits, or rolls back on error.
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT INTO sessions VALUES (?, ?, ?)", (session_id, email, _now()))
    return session_id


def session_exists(session_id: str) -> bool:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT 1 FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    return row is not None


def append_message(session_id: str, role: str, content: str) -> None:
    """Adds a single message (role: 'user' or 'assistant') to the session history."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, content, _now()),
        )


def get_history(session_id: str, limit: int = MAX_HISTORY_MESSAGES) -> list[dict]:
    """Returns the last `limit` messages, oldest first."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in reversed(rows)]
