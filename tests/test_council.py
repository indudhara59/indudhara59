import unittest

from arcade.engine import Arcade

from fakes import FakeGitHub, FakeLLM, issue, make_context, make_readme

ANSWERS = ["- Use a token bucket per client", "```python\n# Python\nbucket = {}\n```",
           "- Not thread-safe; use a lock", "Verdict: token bucket with a lock. Confidence: high"]


class CouncilTests(unittest.TestCase):
    def make(self, issues, *answers):
        gh = FakeGitHub(issues)
        llm = FakeLLM(*answers)
        ctx = make_context(gh=gh, llm=llm, agents={"council": True})
        return gh, llm, ctx, Arcade(ctx, make_readme())

    def test_full_session_hands_off_between_roles(self):
        gh, llm, ctx, arcade = self.make([issue(1, "[council] rate limit an API?")], *ANSWERS)
        arcade.run()
        body = gh.comments[1][0]
        for role in ("Architect", "Coder", "Security Critic", "Moderator"):
            self.assertIn(role, body)
        self.assertIn("```\n# Python\nbucket = {}\n```", body)  # fences normalised
        critic_prompt = llm.prompts[2][1]
        self.assertIn("CODER:\n# Python", critic_prompt)          # critic sees coder output
        readme = arcade.readme_path.read_text()
        self.assertIn("1 sessions held", readme)
        self.assertIn("token bucket with a lock", readme)

    def test_offline_recess(self):
        gh, _, _, arcade = self.make([issue(1, "[council] anything")])
        arcade.run()
        self.assertIn("in recess", gh.comments[1][0])

    def test_agent_daily_limit(self):
        issues = [issue(n, f"[council] q{n}") for n in range(1, 4)]
        gh, _, _, arcade = self.make(issues, *(ANSWERS * 3))
        arcade.run()
        self.assertIn("arcade:limit", gh.closed[3][1])
        self.assertNotIn("arcade:limit", gh.closed[2][1])


if __name__ == "__main__":
    unittest.main()
