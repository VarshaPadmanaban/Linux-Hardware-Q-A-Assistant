from dataclasses import dataclass, field


@dataclass
class Conversation:
    last_topic: str | None = None
    recent_topics: list[str] = field(default_factory=list)

    def remember(self, topic: str) -> None:
        self.last_topic = topic
        if topic not in self.recent_topics:
            self.recent_topics.append(topic)
        self.recent_topics = self.recent_topics[-5:]


class ConversationStore:
    def __init__(self):
        self._sessions: dict[str, Conversation] = {}

    def get(self, session_id: str) -> Conversation:
        return self._sessions.setdefault(session_id, Conversation())

    def reset(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
