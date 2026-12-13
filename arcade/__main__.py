"""Command line entry point: python -m arcade {run,render}."""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from .agents import Context
from .config import REPO_DIR, load_config
from .engine import Arcade
from .github_api import GitHub
from .llm import LLM
from .store import Store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="arcade", description="Neural Arcade agents")
    parser.add_argument("command", choices=["run", "render", "ping"],
                        help="run: tick agents, answer issues, redraw README; render: redraw only; ping: test the model")
    parser.add_argument("--readme", type=Path, default=REPO_DIR / "README.md")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config()
    token = os.environ.get(config.api_key_env, "")
    llm = LLM(config.model, token=token, endpoint=config.endpoint)
    ctx = Context(config=config, store=Store(), llm=llm, gh=GitHub())
    arcade = Arcade(ctx, args.readme)
    if args.command == "ping":
        if not token:
            print(f"No {config.api_key_env} secret set: agents use their offline answers.")
            return 1
        print(ctx.llm.chat("Reply with one short sentence.", "Say hello to the Neural Arcade.", max_tokens=40))
        return 0
    if args.command == "render":
        arcade.render()
        ctx.store.save()
    else:
        arcade.run()
    mode = "online" if token else f"offline ({config.api_key_env} not set)"
    logging.getLogger("arcade").info("done, model %s, calls: %s", mode, ctx.llm.calls)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
