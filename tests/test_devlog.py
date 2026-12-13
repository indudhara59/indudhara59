import unittest
import xml.dom.minidom

from arcade.engine import Arcade

from fakes import FakeGitHub, FakeLLM, make_context, make_readme

REPOS = [
    {"name": "pader-city", "full_name": "indudhara59/pader-city", "language": "TypeScript",
     "stargazers_count": 3, "description": "3D Paderborn", "pushed_at": "2026-12-13T10:00:00Z", "fork": False},
    {"name": "aegis-llm-gateway", "full_name": "indudhara59/aegis-llm-gateway", "language": "Python",
     "stargazers_count": 1, "description": "LLM gateway", "pushed_at": "2026-12-01T10:00:00Z", "fork": False},
    {"name": "old-fork", "full_name": "x/old-fork", "language": "C", "stargazers_count": 99,
     "pushed_at": "2026-12-13T10:00:00Z", "fork": True},
]
COMMITS = {"indudhara59/pader-city": [
    {"commit": {"message": "Add rain weather system\n\nlong body"}},
    {"commit": {"message": "Merge branch 'stage-4'"}},
    {"commit": {"message": "Fix car <script> physics @someone"}},
]}


class DevLogTests(unittest.TestCase):
    def make(self, *answers):
        gh = FakeGitHub(repos=REPOS, commits=COMMITS)
        llm = FakeLLM(*answers)
        ctx = make_context(gh=gh, llm=llm, agents={"devlog": True})
        return llm, ctx, Arcade(ctx, make_readme())

    def test_writes_log_from_real_commits(self):
        llm, ctx, arcade = self.make({"lines": ["[SHIPPED] Rain weather in Pader City", "[FIXED] Car physics"]})
        arcade.run()
        prompt = llm.prompts[0][1]
        self.assertIn("Add rain weather system", prompt)
        self.assertNotIn("Merge branch", prompt)
        self.assertNotIn("long body", prompt)
        state = ctx.store.ns("devlog")["profile"]
        self.assertEqual(state["repos"], 2)          # fork excluded
        self.assertEqual(state["stars"], 4)
        self.assertEqual(state["commits_week"], 2)
        readme = arcade.readme_path.read_text()
        self.assertIn("[SHIPPED] Rain weather in Pader City", readme)
        self.assertIn("./assets/arcade-telemetry.svg", readme)

    def test_svg_is_valid_xml(self):
        _, _, arcade = self.make()
        arcade.run()
        svg = (arcade.readme_path.parent / "assets" / "arcade-telemetry.svg").read_text()
        xml.dom.minidom.parseString(svg)
        self.assertIn("TypeScript", svg)

    def test_offline_fallback_and_once_per_day(self):
        llm, ctx, arcade = self.make()
        arcade.run()
        self.assertIn("[SHIPPED] pader-city: 2 commits this week", arcade.readme_path.read_text())
        calls = llm.calls
        arcade.run()
        self.assertEqual(llm.calls, calls)  # no second fetch the same day


if __name__ == "__main__":
    unittest.main()
