"""Make untrusted text (visitor input and model output) safe to publish."""

from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"), None)
_URL = re.compile(r"(?i)\b(?:https?|ftp|file|javascript|data):\S+|\bwww\.\S+")
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_TAG = re.compile(r"<[^>]{0,500}>")
_MENTION = re.compile(r"(?<![\w`])@(?=[A-Za-z0-9-])")
_SECRET = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+!|~])")


def normalize(text: str) -> str:
    """NFKC-normalise, drop zero-width and control characters."""
    text = unicodedata.normalize("NFKC", text or "").translate(_ZERO_WIDTH)
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def redact_secrets(text: str) -> str:
    return _SECRET.sub("[redacted]", text)


def neutralize_mentions(text: str) -> str:
    """Stop @handles from pinging people."""
    return _MENTION.sub("@​", text)


def safe_comment(text: str, limit: int = 6000) -> str:
    """Model output posted as an issue comment."""
    text = normalize(text)
    text = _MD_IMAGE.sub("[image removed]", text)
    text = _HTML_TAG.sub("", text)
    text = redact_secrets(neutralize_mentions(text))
    return text[:limit].rstrip()


def plain(text: str, limit: int = 140) -> str:
    """Single line of plain text: no links, tags, secrets, backticks or newlines."""
    text = normalize(text)
    text = _URL.sub("link", text)
    text = _HTML_TAG.sub("", text)
    text = redact_secrets(text).replace("`", "'")
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def escape_md(text: str) -> str:
    """Escape Markdown so text renders literally (and cannot ping anyone)."""
    return neutralize_mentions(_MD_SPECIAL.sub(r"\\\1", text))


def safe_inline(text: str, limit: int = 140) -> str:
    """Single-line text for the README: no links, markup, mentions or tables."""
    return escape_md(plain(text, limit))


def safe_block(text: str, limit: int = 900) -> str:
    """Multi-line text placed inside a fenced ```text block in the README."""
    text = normalize(text)
    text = _URL.sub("link", text)
    text = redact_secrets(text).replace("```", "'''")
    text = "\n".join(line.rstrip() for line in text.splitlines())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def handle(login: str) -> str:
    """A GitHub login rendered as a link that does not notify the user."""
    login = re.sub(r"[^A-Za-z0-9-]", "", login or "")[:39] or "anonymous"
    return f"[{login}](https://github.com/{login})"
