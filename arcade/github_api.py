"""Minimal GitHub REST client for the endpoints the agents use."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API = "https://api.github.com"


class GitHub:
    def __init__(self, repo: str | None = None, token: str | None = None) -> None:
        self.repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
        self.token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")

    def request(self, method: str, path: str, body: dict | None = None,
                query: dict | None = None) -> Any:
        url = API + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "neural-arcade",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    # Issues -----------------------------------------------------------------
    def open_issues(self, limit: int = 50) -> list[dict]:
        items = self.request("GET", f"/repos/{self.repo}/issues",
                             query={"state": "open", "per_page": limit, "sort": "created", "direction": "asc"})
        return [i for i in items if "pull_request" not in i]

    def comment(self, number: int, body: str) -> None:
        self.request("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body})

    def close(self, number: int, reason: str = "completed", labels: list[str] | None = None) -> None:
        payload: dict[str, Any] = {"state": "closed", "state_reason": reason}
        if labels:
            payload["labels"] = labels
        self.request("PATCH", f"/repos/{self.repo}/issues/{number}", payload)

    def ensure_label(self, name: str, color: str, description: str = "") -> None:
        try:
            self.request("POST", f"/repos/{self.repo}/labels",
                         {"name": name, "color": color, "description": description})
        except urllib.error.HTTPError as err:  # 422: already exists
            if err.code != 422:
                raise

    # Profile data -----------------------------------------------------------
    def user_repos(self, user: str, limit: int = 100) -> list[dict]:
        return self.request("GET", f"/users/{user}/repos",
                            query={"per_page": limit, "sort": "pushed", "type": "owner"})

    def repo_commits(self, full_name: str, since: str, author: str, limit: int = 20) -> list[dict]:
        return self.request("GET", f"/repos/{full_name}/commits",
                            query={"since": since, "author": author, "per_page": limit})

