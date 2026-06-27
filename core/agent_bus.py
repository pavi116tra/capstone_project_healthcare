"""
core/agent_bus.py
─────────────────
Simple in-memory pub/sub message bus for agent-to-agent communication.
Agents publish their results; other agents can subscribe to relevant topics.
"""

from datetime import datetime


class AgentBus:
    """
    Simple in-memory pub/sub message bus for agent-to-agent communication.
    Agents publish their results; other agents can subscribe to relevant topics.
    """

    def __init__(self):
        self._store: dict = {}   # topic -> latest message
        self._log: list = []     # chronological message log

    def publish(self, agent_name: str, topic: str, data: dict) -> None:
        """Agent publishes a result to a topic."""
        message = {
            "from": agent_name,
            "topic": topic,
            "data": data,
            "timestamp": datetime.now().isoformat(),
        }
        self._store[topic] = message
        self._log.append(message)

    def get(self, topic: str) -> dict:
        """Get the latest message on a topic."""
        return self._store.get(topic, {})

    def get_all(self) -> list:
        """Get full message log — used by DebateAgent."""
        return list(self._log)

    def clear(self) -> None:
        """Clear bus for new session."""
        self._store = {}
        self._log = []
