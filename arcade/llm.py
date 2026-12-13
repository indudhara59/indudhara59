"""Client for the GitHub Models inference API (OpenAI-compatible).

Inside GitHub Actions the built-in GITHUB_TOKEN works as the key when the
workflow grants `models: read`, so no extra secret is needed.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request

ENDPOINT = "https://models.github.ai/inference/chat/completions"

log = logging.getLogger("arcade.llm")


class LLMUnavailable(RuntimeError):
    """The model could not be reached or returned nothing usable."""


class LLM:
    def __init__(self, model: str, token: str | None = None, endpoint: str = ENDPOINT,
                 retries: int = 3, timeout: int = 60) -> None:
        self.model = model
        self.token = token if token is not None else os.environ.get("GITHUB_TOKEN", "")
        self.endpoint = endpoint
        self.retries = retries
        self.timeout = timeout
        self.calls = 0

    @property
    def available(self) -> bool:
        return bool(self.token)

    def _post(self, payload: dict) -> dict:
        if not self.token:
            raise LLMUnavailable("no token")
        body = json.dumps(payload).encode()
        delay = 2.0
        for attempt in range(self.retries):
            req = urllib.request.Request(self.endpoint, data=body, method="POST", headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            })
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    status, ctype = resp.status, resp.headers.get("Content-Type", "")
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    log.warning("model returned non-JSON (HTTP %s, %s, %d bytes): %r",
                                status, ctype, len(raw), raw[:300])
                    raise
                self.calls += 1
                return data
            except urllib.error.HTTPError as err:
                detail = err.read()[:300].decode("utf-8", "replace")
                log.warning("model HTTP %s: %s", err.code, detail)
                retryable = err.code == 429 or err.code >= 500
                if not retryable or attempt == self.retries - 1:
                    raise LLMUnavailable(f"HTTP {err.code}") from err
                wait = float(err.headers.get("Retry-After") or delay)
                time.sleep(min(wait, 30))
                delay *= 2
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
                if attempt == self.retries - 1:
                    raise LLMUnavailable(str(err)) from err
                time.sleep(delay)
                delay *= 2
        raise LLMUnavailable("exhausted retries")

    def chat(self, system: str, user: str, *, max_tokens: int = 600,
             temperature: float = 0.4, json_mode: bool = False) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post(payload)
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as err:
            log.warning("unexpected model response: %s", json.dumps(data)[:300])
            raise LLMUnavailable("malformed response") from err
        if not text.strip():
            raise LLMUnavailable("empty response")
        return text.strip()

    def chat_json(self, system: str, user: str, *, max_tokens: int = 600,
                  temperature: float = 0.2) -> dict:
        text = self.chat(system, user, max_tokens=max_tokens, temperature=temperature, json_mode=True)
        return parse_json(text)


def parse_json(text: str) -> dict:
    """Parse a JSON object, tolerating code fences or surrounding prose."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise LLMUnavailable("no JSON object in response")
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError as err:
            raise LLMUnavailable("invalid JSON in response") from err
    if not isinstance(value, dict):
        raise LLMUnavailable("JSON response is not an object")
    return value
