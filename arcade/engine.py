"""Orchestrates one workflow run: tick agents, answer issues, redraw README."""

from __future__ import annotations

import logging
import traceback
from pathlib import Path

from . import guard as aegis
from .agents import AGENT_CLASSES, TICKER_CLASSES, Agent, Context, Issue, Reply
from .readme import badge, issue_link, replace_block
from .sanitize import safe_comment
from .store import push_capped

log = logging.getLogger("arcade")

LABELS = {
    "aegis:blocked": ("B91C1C", "Message stopped by Aegis Guard"),
    "arcade:limit": ("6B7280", "Daily play limit reached"),
}


class Arcade:
    def __init__(self, ctx: Context, readme_path: Path) -> None:
        self.ctx = ctx
        self.readme_path = readme_path
        cfg = ctx.config
        self.agents: list[Agent] = [cls(ctx) for cls in AGENT_CLASSES if cfg.agent_enabled(cls.key)]
        self.tickers = [cls(ctx) for cls in TICKER_CLASSES if cfg.agent_enabled(cls.key)]
        self.guard_state = ctx.store.ns("guard")
        self.quota = ctx.store.ns("quota")

    # ------------------------------------------------------------------ run
    def run(self, process_issues: bool = True) -> None:
        if not self.ctx.config.enabled:
            log.info("Arcade disabled in config; only redrawing README.")
        else:
            for unit in [*self.agents, *self.tickers]:
                try:
                    unit.tick()
                except Exception:  # one broken agent must not stop the others
                    log.error("tick failed for %s\n%s", unit.key, traceback.format_exc())
            if process_issues and self.agents:
                self._ensure_labels()
                for raw in self.ctx.gh.open_issues():
                    self.process(Issue.from_api(raw))
        self.render()
        self.ctx.store.save()

    def _ensure_labels(self) -> None:
        meta = self.ctx.store.ns("meta")
        wanted = dict(LABELS)
        for agent in self.agents:
            wanted[agent.label] = (agent.color, f"{agent.name} conversation")
        missing = sorted(set(wanted) - set(meta.get("labels", [])))
        for name in missing:
            color, description = wanted[name]
            self.ctx.gh.ensure_label(name, color, description)
        if missing:
            meta["labels"] = sorted(set(meta.get("labels", [])) | set(missing))

    # -------------------------------------------------------------- issues
    def route(self, issue: Issue) -> Agent | None:
        if issue.user_type == "Bot" or issue.login.endswith("[bot]"):
            return None
        return next((a for a in self.agents if a.matches(issue)), None)

    def _quota_ok(self, login: str, agent: Agent) -> int | None:
        """Return None if the player may play, else the limit that was hit."""
        limits = self.ctx.config.limits
        if login == self.ctx.owner:
            return None
        day = self.quota.get(self.ctx.today, {})
        if day.get("_total", 0) >= limits.global_per_day:
            return limits.global_per_day
        if day.get(login.lower(), 0) >= limits.per_user_per_day:
            return limits.per_user_per_day
        if agent.daily_limit is not None and day.get(f"{login.lower()}:{agent.key}", 0) >= agent.daily_limit:
            return agent.daily_limit
        return None

    def _count(self, login: str, agent: Agent) -> None:
        today = self.ctx.today
        for stale in [d for d in self.quota if d != today]:
            del self.quota[stale]
        day = self.quota.setdefault(today, {})
        for key in ("_total", login.lower(), f"{login.lower()}:{agent.key}"):
            day[key] = day.get(key, 0) + 1

    def process(self, issue: Issue) -> str:
        agent = self.route(issue)
        if agent is None:
            return "ignored"
        gh = self.ctx.gh
        labels = sorted(set(issue.labels) | {agent.label})

        limit = self._quota_ok(issue.login, agent)
        if limit is not None:
            gh.comment(issue.number, self._footer(agent,
                "⏳ **Daily play limit reached.** The arcade runs on a free AI quota, so turns are "
                f"limited (this one: {limit} a day). Come back tomorrow!"))
            gh.close(issue.number, "not_planned", labels + ["arcade:limit"])
            return "limited"

        cfg = self.ctx.config
        verdict = aegis.inspect(
            agent.message(issue), llm=self.ctx.llm,
            block_threshold=cfg.guard.block_threshold,
            review_threshold=cfg.guard.review_threshold,
            max_chars=cfg.limits.max_input_chars,
        )
        self._record_guard(agent, verdict)
        self._count(issue.login, agent)

        if not verdict.allowed:
            gh.comment(issue.number, self._footer(agent,
                "🛡️ **Aegis Guard stopped this message before it reached the agent.**\n\n"
                f"- Detected: `{verdict.category}`\n- Risk score: `{verdict.score:.2f}`\n\n"
                "Nice try, though. Your attempt was added to the public *blocked* counter. "
                "Ask a normal question and the agent will answer."))
            gh.close(issue.number, "not_planned", labels + ["aegis:blocked"])
            return "blocked"

        try:
            reply = agent.handle(issue, verdict.text)
        except Exception:
            log.error("agent %s failed on #%s\n%s", agent.key, issue.number, traceback.format_exc())
            reply = Reply("⚠️ The agent hit an unexpected error. Please try again later.", reason="not_planned")

        gh.comment(issue.number, self._footer(agent, safe_comment(reply.comment)))
        gh.close(issue.number, reply.reason, sorted(set(labels) | set(reply.labels)))
        return "answered"

    def _record_guard(self, agent: Agent, verdict: aegis.Verdict) -> None:
        g = self.guard_state
        g["scanned"] = g.get("scanned", 0) + 1
        if verdict.reviewed_by_model:
            g["model_reviews"] = g.get("model_reviews", 0) + 1
        if not verdict.allowed:
            g["blocked"] = g.get("blocked", 0) + 1
            cats = g.setdefault("categories", {})
            cats[verdict.category] = cats.get(verdict.category, 0) + 1
            push_capped(g.setdefault("recent", []),
                        {"date": self.ctx.today, "agent": agent.key, "category": verdict.category,
                         "score": verdict.score}, 5)

    def _footer(self, agent: Agent, text: str) -> str:
        again = issue_link(self.ctx.owner, agent.template)
        return (f"{text}\n\n---\n<sub>{agent.emoji} {agent.name} · 🛡️ screened by Aegis Guard · "
                f"🕹️ [Neural Arcade](https://github.com/{self.ctx.owner}) · [play again]({again})</sub>")

    # -------------------------------------------------------------- README
    def board(self) -> str:
        cfg = self.ctx.config
        g = self.guard_state
        rows = ["| Agent | What it does | Talk to it |", "|---|---|---|"]
        for agent in self.agents:
            link = issue_link(cfg.owner, agent.template)
            button = f'<a href="{link}"><img src="{badge(agent.prefix.strip("[]").upper(), agent.color)}" alt="Open {agent.name}"/></a>'
            rows.append(f"| {agent.emoji} **{agent.name}** | {agent.tagline} | {button} |")
        for ticker in self.tickers:
            rows.append(f"| {ticker.emoji} **{ticker.name}** | {ticker.tagline} | runs on its own |")
        rows.append("| 🛡️ **Aegis Guard** | Screens every message for prompt injection, jailbreaks and "
                    "secret-extraction before any agent sees it | always on |")
        status = "ONLINE" if cfg.enabled else "PAUSED"
        stats = (f"```text\n[AEGIS] status {status:<8} messages scanned {g.get('scanned', 0):>5}   "
                 f"attacks blocked {g.get('blocked', 0):>4}   model reviews {g.get('model_reviews', 0):>4}\n```")
        how = ("<sub>Click a button → a GitHub issue opens with a short form → submit it → an agent "
               "replies on the issue in about a minute and this README updates itself.</sub>")
        parts = ["\n".join(rows), stats, how]
        if not self.agents:
            parts.append("```text\n[BOOT] Agents are coming online stage by stage...\n```")
        parts += [block for unit in [*self.agents, *self.tickers] if (block := unit.render())]
        return "\n\n".join(parts)

    def render(self) -> bool:
        document = self.readme_path.read_text(encoding="utf-8")
        updated = replace_block(document, "AGENTS", self.board())
        for ticker in self.tickers:
            extra = getattr(ticker, "render_blocks", None)
            if extra:
                for name, content in extra(self.readme_path.parent).items():
                    updated = replace_block(updated, name, content)
        if updated != document:
            self.readme_path.write_text(updated, encoding="utf-8")
            return True
        return False
