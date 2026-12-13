"""Agent registry. Order here is the order on the README board."""

from __future__ import annotations

from .ask import AskAgent
from .council import CouncilAgent
from .devlog import DevLogTicker
from .raid import RaidAgent
from .base import Agent, Context, Issue, Reply, Ticker

AGENT_CLASSES: list[type[Agent]] = [AskAgent, RaidAgent, CouncilAgent]
TICKER_CLASSES: list[type[Ticker]] = [DevLogTicker]

__all__ = ["Agent", "Context", "Issue", "Reply", "Ticker", "AGENT_CLASSES", "TICKER_CLASSES"]
