"""
core/memory.py
──────────────
Short-term session memory store for FarmSense AI agents.
Keeps track of conversation context within a session.
"""

from datetime import datetime
from typing import Any


class SessionMemory:
    """
    Dictionary-backed in-memory store for session-level context.
    Each session is keyed by session_id (default 'default').
    """

    def __init__(self):
        self._sessions: dict[str, dict] = {}

    def _ensure_session(self, session_id: str) -> None:
        if session_id not in self._sessions:
            self._sessions[session_id] = {
                "created_at": datetime.now().isoformat(),
                "history": [],
                "context": {},
            }

    def set(self, key: str, value: Any, session_id: str = "default") -> None:
        """Store a key-value pair for the given session."""
        self._ensure_session(session_id)
        self._sessions[session_id]["context"][key] = value

    def get(self, key: str, default: Any = None, session_id: str = "default") -> Any:
        """Retrieve a value by key for the given session."""
        self._ensure_session(session_id)
        return self._sessions[session_id]["context"].get(key, default)

    def append_history(self, role: str, content: str, session_id: str = "default") -> None:
        """Append a message to conversation history."""
        self._ensure_session(session_id)
        self._sessions[session_id]["history"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })

    def get_history(self, session_id: str = "default", last_n: int = 10) -> list:
        """Return last N conversation turns."""
        self._ensure_session(session_id)
        return self._sessions[session_id]["history"][-last_n:]

    def get_context(self, session_id: str = "default") -> dict:
        """Return the full context dict for a session."""
        self._ensure_session(session_id)
        return dict(self._sessions[session_id]["context"])

    def clear_session(self, session_id: str = "default") -> None:
        """Clear a session entirely."""
        if session_id in self._sessions:
            del self._sessions[session_id]

    def clear_all(self) -> None:
        """Clear all sessions."""
        self._sessions = {}
