"""Tiny keyword retriever over the approved knowledge (no dependencies)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from .config import PACKAGE_DIR

KNOWLEDGE_FILE = PACKAGE_DIR / "knowledge" / "profile.md"

_STOP = set("""a an and are as at be by can do does for from has have he him his how i in is it
its me my of on or so that the their them there this to was what when where which who why will
with you your about tell any some more also into than then just like""".split())
_WORD = re.compile(r"[a-z0-9][a-z0-9+#.-]*")


@dataclass
class Chunk:
    title: str
    text: str
    source: str = ""

    def tokens(self) -> list[str]:
        return tokenize(f"{self.title} {self.title} {self.text}")


def tokenize(text: str) -> list[str]:
    words: list[str] = []
    for raw in _WORD.findall(text.lower().replace("_", "-")):
        word = raw.strip(".-")
        words.append(word)
        if "-" in word or "." in word:  # "pader-city" also matches "pader" and "city"
            words.extend(re.split(r"[-.]", word))
    return [w for w in words if len(w) > 1 and w not in _STOP]


def load_profile(path: Path = KNOWLEDGE_FILE) -> list[Chunk]:
    chunks: list[Chunk] = []
    title, lines = "", []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if title:
                chunks.append(Chunk(title, " ".join(lines).strip()))
            title, lines = line[3:].strip(), []
        elif title:
            lines.append(line.strip())
    if title:
        chunks.append(Chunk(title, " ".join(lines).strip()))
    return chunks


def repo_chunks(repos: list[dict]) -> list[Chunk]:
    out = []
    for r in repos:
        bits = [r.get("description") or "", f"Language: {r['language']}." if r.get("language") else ""]
        if r.get("homepage"):
            bits.append(f"Live: {r['homepage']}")
        out.append(Chunk(r["name"], " ".join(b for b in bits if b), r.get("html_url", "")))
    return out


def search(query: str, chunks: list[Chunk], k: int = 6) -> list[Chunk]:
    q = set(tokenize(query))
    if not q or not chunks:
        return []
    docs = [c.tokens() for c in chunks]
    n = len(docs)
    df = {t: sum(1 for d in docs if t in d) for t in q}
    scored = []
    for chunk, words in zip(chunks, docs):
        counts = {t: words.count(t) for t in q if t in words}
        if not counts:
            continue
        score = sum((1 + math.log(c)) * math.log(1 + n / df[t]) for t, c in counts.items())
        boost = 1.0 if chunk.source else 1.6  # approved profile facts beat repo blurbs
        scored.append((boost * score / math.sqrt(len(words) + 5), chunk))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [c for _, c in scored[:k]]
