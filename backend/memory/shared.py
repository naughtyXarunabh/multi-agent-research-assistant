from __future__ import annotations

from typing import Any
from datetime import datetime, timezone


class SharedMemory:
    def __init__(self, task_id: str):
        self.task_id = task_id
        self._store: dict[str, Any] = {}
        self._history: list[dict] = []

    def get(self, key: str, default: Any = None) -> Any:
        return self._store.get(key, default)

    def set(self, key: str, value: Any):
        self._store[key] = value
        self._history.append({
            "action": "set",
            "key": key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def append(self, key: str, value: Any):
        if key not in self._store:
            self._store[key] = []
        self._store[key].append(value)
        self._history.append({
            "action": "append",
            "key": key,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def keys(self) -> list[str]:
        return list(self._store.keys())

    def snapshot(self) -> dict[str, Any]:
        return dict(self._store)

    def clear(self):
        self._store.clear()
        self._history.clear()
