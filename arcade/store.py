"""Small JSON state store kept in the repository."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .config import PACKAGE_DIR

DEFAULT_STATE = PACKAGE_DIR / "data" / "state.json"


class Store:
    """Namespaced JSON document. Each agent owns one namespace."""

    def __init__(self, path: Path = DEFAULT_STATE) -> None:
        self.path = path
        self.data: dict[str, Any] = {}
        if path.exists():
            self.data = json.loads(path.read_text(encoding="utf-8") or "{}")

    def ns(self, name: str) -> dict[str, Any]:
        return self.data.setdefault(name, {})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, self.path)


def push_capped(items: list, item: Any, cap: int) -> list:
    """Prepend an item and keep at most `cap` entries."""
    items.insert(0, item)
    del items[cap:]
    return items
