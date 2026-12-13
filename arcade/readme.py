"""Replace generated blocks in README.md between marker comments."""

from __future__ import annotations

import re


def replace_block(document: str, name: str, content: str) -> str:
    start = f"<!-- ARCADE:{name}:START -->"
    end = f"<!-- ARCADE:{name}:END -->"
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(document):
        raise KeyError(f"README has no {name} block")
    return pattern.sub(lambda _: f"{start}\n{content.strip()}\n{end}", document, count=1)


def issue_link(owner: str, template: str) -> str:
    return f"https://github.com/{owner}/{owner}/issues/new?template={template}"


def badge(label: str, color: str, logo: str = "github") -> str:
    safe = label.replace("-", "--").replace("_", "__").replace(" ", "_")
    return f"https://img.shields.io/badge/{safe}-{color}?style=for-the-badge&logo={logo}&logoColor=white"
