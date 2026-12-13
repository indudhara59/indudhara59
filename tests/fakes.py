"""Test doubles for the GitHub API and the model."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from arcade.agents import Context
from arcade.config import Config, GuardSettings, Limits
from arcade.llm import LLMUnavailable
from arcade.store import Store


class FakeGitHub:
    def __init__(self, issues: list[dict] | None = None, repos: list[dict] | None = None,
                 commits: dict[str, list[dict]] | None = None) -> None:
        self.issues = issues or []
        self.repos = repos or []
        self.commits = commits or {}
        self.comments: dict[int, list[str]] = {}
        self.closed: dict[int, tuple[str, list[str]]] = {}
        self.labels: list[str] = []

    def open_issues(self, limit: int = 50) -> list[dict]:
        return [i for i in self.issues if i["number"] not in self.closed]

    def comment(self, number: int, body: str) -> None:
        self.comments.setdefault(number, []).append(body)

    def close(self, number: int, reason: str = "completed", labels: list[str] | None = None) -> None:
        self.closed[number] = (reason, labels or [])

    def ensure_label(self, name: str, color: str, description: str = "") -> None:
        self.labels.append(name)

    def user_repos(self, user: str, limit: int = 100) -> list[dict]:
        return self.repos

    def repo_commits(self, full_name: str, since: str, author: str, limit: int = 20) -> list[dict]:
        return self.commits.get(full_name, [])


class FakeLLM:
    """Returns scripted answers in order; raises when the script is empty."""

    def __init__(self, *answers: str | dict | Exception) -> None:
        self.answers = list(answers)
        self.prompts: list[tuple[str, str]] = []
        self.calls = 0
        self.available = True

    def _next(self, system: str, user: str):
        self.prompts.append((system, user))
        self.calls += 1
        if not self.answers:
            raise LLMUnavailable("script exhausted")
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def chat(self, system: str, user: str, **_: object) -> str:
        answer = self._next(system, user)
        return json.dumps(answer) if isinstance(answer, dict) else answer

    def chat_json(self, system: str, user: str, **_: object) -> dict:
        answer = self._next(system, user)
        return answer if isinstance(answer, dict) else json.loads(answer)


def issue(number: int, title: str, body: str = "", login: str = "visitor", user_type: str = "User") -> dict:
    return {"number": number, "title": title, "body": body,
            "user": {"login": login, "type": user_type}, "labels": []}


def make_context(gh=None, llm=None, agents: dict[str, bool] | None = None,
                 now: datetime | None = None) -> Context:
    tmp = Path(tempfile.mkdtemp())
    config = Config(enabled=True, model="test", owner="indudhara59",
                    limits=Limits(per_user_per_day=3, global_per_day=10, max_input_chars=1500),
                    guard=GuardSettings(), agents=agents or {})
    return Context(config=config, store=Store(tmp / "state.json"), llm=llm or FakeLLM(),
                   gh=gh or FakeGitHub(), now=now or datetime(2026, 12, 14, 12, tzinfo=timezone.utc))


README_TEMPLATE = """# Test
<!-- ARCADE:AGENTS:START -->
old
<!-- ARCADE:AGENTS:END -->
<!-- ARCADE:DEVLOG:START -->
old
<!-- ARCADE:DEVLOG:END -->
<!-- ARCADE:STATS:START -->
old
<!-- ARCADE:STATS:END -->
"""


def make_readme() -> Path:
    path = Path(tempfile.mkdtemp()) / "README.md"
    path.write_text(README_TEMPLATE, encoding="utf-8")
    return path
