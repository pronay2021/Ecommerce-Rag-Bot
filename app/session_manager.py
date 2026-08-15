import json
import uuid
from datetime import datetime, timezone
from threading import Lock

from app.config import SESSIONS_FILE, MAX_HISTORY_MESSAGES


_file_lock = Lock()


def _load_all_sessions() -> dict:
    if not SESSIONS_FILE.exists():
        return {}
    with open(SESSIONS_FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}


def _save_all_sessions(sessions: dict) -> None:
    SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SESSIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(sessions, f, indent=2)


def create_session(email: str) -> str:
    """Creates a new session for the given email and returns its session_id."""
    session_id = str(uuid.uuid4())

    with _file_lock:
        sessions = _load_all_sessions()
        sessions[session_id] = {
            "email": email,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "messages": [],
        }
        _save_all_sessions(sessions)

    return session_id


def get_session(session_id: str) -> dict | None:
    sessions = _load_all_sessions()
    return sessions.get(session_id)


def append_message(session_id: str, role: str, content: str) -> None:
    """Adds a single message (role: 'user' or 'assistant') to the session history."""
    with _file_lock:
        sessions = _load_all_sessions()
        if session_id not in sessions:
            raise ValueError(f"Unknown session_id: {session_id}")

        sessions[session_id]["messages"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        _save_all_sessions(sessions)


def get_history(session_id: str, limit: int = MAX_HISTORY_MESSAGES) -> list[dict]:

    session = get_session(session_id)
    if not session:
        return []

    messages = session["messages"][-limit:]
    return [{"role": m["role"], "content": m["content"]} for m in messages]
