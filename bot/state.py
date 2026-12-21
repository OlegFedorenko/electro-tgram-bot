import json
import os
import tempfile
from pathlib import Path

DEFAULT_PATH = Path("data/state.json")


class State:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path = Path(path)
        self.subscribers: set[int] = set()
        self.last_post_id: int | None = None
        self.last_emergency_post_id: int | None = None
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.subscribers = {int(c) for c in data.get("subscribers", [])}
        self.last_post_id = data.get("last_post_id")
        self.last_emergency_post_id = data.get("last_emergency_post_id")

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "subscribers": sorted(self.subscribers), "last_post_id": self.last_post_id,
            "last_emergency_post_id": self.last_emergency_post_id,
        }
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".state-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def subscribe(self, chat_id: int) -> bool:
        if chat_id in self.subscribers:
            return False
        self.subscribers.add(chat_id)
        self.save()
        return True

    def unsubscribe(self, chat_id: int) -> bool:
        if chat_id not in self.subscribers:
            return False
        self.subscribers.discard(chat_id)
        self.save()
        return True
