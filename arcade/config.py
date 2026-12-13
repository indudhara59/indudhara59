"""Configuration loading."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent
DEFAULT_CONFIG = PACKAGE_DIR / "config.json"


@dataclass
class Limits:
    per_user_per_day: int = 5
    global_per_day: int = 150
    max_input_chars: int = 1500


@dataclass
class GuardSettings:
    block_threshold: float = 0.75
    review_threshold: float = 0.35


@dataclass
class Config:
    enabled: bool = True
    model: str = "llama-3.3-70b-versatile"
    endpoint: str = "https://api.groq.com/openai/v1/chat/completions"
    api_key_env: str = "GROQ_API_KEY"
    owner: str = "indudhara59"
    limits: Limits = field(default_factory=Limits)
    guard: GuardSettings = field(default_factory=GuardSettings)
    agents: dict[str, bool] = field(default_factory=dict)
    hidden_repos: list[str] = field(default_factory=list)
    skip_undocumented_repos: bool = True

    def repo_visible(self, repo: dict) -> bool:
        hidden = {name.lower() for name in self.hidden_repos} | {self.owner.lower()}
        if repo.get("fork") or repo.get("private") or str(repo.get("name", "")).lower() in hidden:
            return False
        if self.skip_undocumented_repos and not (repo.get("description") or repo.get("homepage")):
            return False
        return True

    def agent_enabled(self, key: str) -> bool:
        return self.enabled and self.agents.get(key, False)


def load_config(path: Path = DEFAULT_CONFIG) -> Config:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Config(
        enabled=bool(raw.get("enabled", True)),
        model=str(raw.get("model", Config.model)),
        endpoint=str(raw.get("endpoint", Config.endpoint)),
        api_key_env=str(raw.get("api_key_env", Config.api_key_env)),
        owner=str(raw.get("owner", "indudhara59")),
        limits=Limits(**raw.get("limits", {})),
        guard=GuardSettings(**raw.get("guard", {})),
        agents={k: bool(v) for k, v in raw.get("agents", {}).items()},
        hidden_repos=[str(r) for r in raw.get("hidden_repos", [])],
        skip_undocumented_repos=bool(raw.get("skip_undocumented_repos", True)),
    )
