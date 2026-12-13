"""Common agent interface."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ..config import Config
    from ..github_api import GitHub
    from ..llm import LLM
    from ..store import Store


@dataclass
class Issue:
    number: int
    title: str
    body: str
    login: str
    user_type: str = "User"
    labels: list[str] = field(default_factory=list)

    @classmethod
    def from_api(cls, raw: dict) -> "Issue":
        return cls(
            number=int(raw["number"]),
            title=raw.get("title") or "",
            body=raw.get("body") or "",
            login=(raw.get("user") or {}).get("login", ""),
            user_type=(raw.get("user") or {}).get("type", "User"),
            labels=[lbl["name"] for lbl in raw.get("labels", []) if isinstance(lbl, dict)],
        )


@dataclass
class Reply:
    comment: str
    labels: list[str] = field(default_factory=list)
    reason: str = "completed"


@dataclass
class Context:
    config: "Config"
    store: "Store"
    llm: "LLM"
    gh: "GitHub"
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def owner(self) -> str:
        return self.config.owner

    @property
    def today(self) -> str:
        return self.now.strftime("%Y-%m-%d")


_FORM_HEADING = re.compile(r"^###\s+.*$", re.M)


def form_text(body: str) -> str:
    """Flatten an issue-form body to the visitor's own words."""
    text = _FORM_HEADING.sub("", body or "")
    text = text.replace("_No response_", "")
    return "\n".join(line for line in (l.rstrip() for l in text.splitlines()) if line).strip()


class Agent:
    """An agent that visitors reach through an issue title prefix."""

    key = ""
    name = ""
    emoji = ""
    tagline = ""
    template = ""
    color = "7C3AED"
    daily_limit: int | None = None  # extra per-player cap for expensive agents

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.state = ctx.store.ns(self.key)

    @property
    def prefix(self) -> str:
        return f"[{self.key}]"

    @property
    def label(self) -> str:
        return f"arcade:{self.key}"

    def matches(self, issue: Issue) -> bool:
        return issue.title.strip().lower().startswith(self.prefix) or self.label in issue.labels

    def message(self, issue: Issue) -> str:
        title = issue.title.strip()
        if title.lower().startswith(self.prefix):
            title = title[len(self.prefix):].strip(" :-")
        body = form_text(issue.body)
        return "\n".join(part for part in (title, body) if part).strip()

    def handle(self, issue: Issue, text: str) -> Reply:  # pragma: no cover - abstract
        raise NotImplementedError

    def tick(self) -> None:
        """Scheduled work (runs on every workflow run)."""

    def render(self) -> str:
        """Markdown block for the README, or an empty string."""
        return ""


class Ticker:
    """A scheduled agent with no visitor input (for example the dev-log)."""

    key = ""
    name = ""
    emoji = ""
    tagline = ""

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.state = ctx.store.ns(self.key)

    def tick(self) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    def render(self) -> str:
        return ""
