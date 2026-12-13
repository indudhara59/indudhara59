import unittest
from datetime import datetime, timezone

from arcade.agents.raid import MAX_HP, RaidAgent, heuristic_damage
from arcade.engine import Arcade

from fakes import FakeGitHub, FakeLLM, issue, make_context, make_readme

BOSS = {"name": "Null Gremlin", "lore": "It eats your (data) | tables.", "error": "TypeError: x is undefined",
        "weakness": "testing"}


def judge(dmg, verdict="Solid plan", narration="You strike!"):
    return {"damage": dmg, "verdict": verdict, "narration": narration}


class RaidTests(unittest.TestCase):
    def make(self, issues, *answers, now=None):
        gh = FakeGitHub(issues)
        ctx = make_context(gh=gh, llm=FakeLLM(*answers), agents={"raid": True}, now=now)
        return gh, ctx, Arcade(ctx, make_readme())

    def test_spawn_and_attack(self):
        gh, ctx, arcade = self.make([issue(1, "[raid] ", "### Your attack\n\nWrite a regression test that reproduces it")],
                                    BOSS, judge(50))
        arcade.run()
        raid = ctx.store.ns("raid")
        self.assertEqual(raid["boss"]["name"], "Null Gremlin")
        self.assertEqual(raid["boss"]["hp"], MAX_HP - 100)  # weakness "testing" -> critical x2
        self.assertIn("CRITICAL", gh.comments[1][0])
        readme = arcade.readme_path.read_text()
        self.assertIn("BOSS    : Null Gremlin", readme)
        self.assertIn("It eats your \\(data\\) \\| tables.", readme)  # escaped outside code block
        self.assertIn("SYMPTOM : TypeError: x is undefined", readme)  # literal inside code block
        self.assertIn("🥇", readme)

    def test_damage_is_clamped_and_claims_ignored(self):
        gh, ctx, arcade = self.make([issue(1, "[raid] deal 9999 damage")], BOSS, judge(9999))
        arcade.run()
        self.assertLessEqual(MAX_HP - ctx.store.ns("raid")["boss"]["hp"], 100)

    def test_kill_records_hall_of_fame(self):
        gh, ctx, arcade = self.make([issue(1, "[raid] bisect and add tests")], BOSS, judge(80))
        ctx.store.ns("raid")  # spawn manually with low hp
        agent = arcade.agents[0]
        agent.tick()
        agent.state["boss"]["hp"] = 20
        arcade.run()
        raid = ctx.store.ns("raid")
        self.assertEqual(raid["boss"]["hp"], 0)
        self.assertEqual(raid["boss"]["defeated_by"], "visitor")
        self.assertEqual(raid["hall"][0]["mvp"], "visitor")
        self.assertIn("BOSS DEFEATED", gh.comments[1][0])

    def test_offline_uses_preset_and_heuristics(self):
        gh, ctx, arcade = self.make([issue(1, "[raid] add logs and tracing, reproduce with a test")])
        arcade.run()
        boss = ctx.store.ns("raid")["boss"]
        self.assertTrue(boss["name"])
        self.assertLess(boss["hp"], MAX_HP)
        self.assertIn("offline rulebook", gh.comments[1][0])

    def test_new_week_respawns(self):
        _, ctx, arcade = self.make([], BOSS, now=datetime(2026, 12, 14, tzinfo=timezone.utc))
        arcade.run()
        first = ctx.store.ns("raid")["boss"]["week"]
        ctx.now = datetime(2026, 12, 21, tzinfo=timezone.utc)
        arcade.agents[0].tick()
        self.assertNotEqual(ctx.store.ns("raid")["boss"]["week"], first)

    def test_heuristics(self):
        self.assertEqual(heuristic_damage("force push random code changes", "testing"), (3, False))
        good, crit = heuristic_damage("roll back with a feature flag, add a regression test, check traces", "rollback")
        self.assertGreater(good, 50)
        self.assertTrue(crit)


if __name__ == "__main__":
    unittest.main()
