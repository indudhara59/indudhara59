import unittest

from arcade.agents.ask import AskAgent
from arcade.engine import Arcade
from arcade.retrieval import load_profile, search

from fakes import FakeGitHub, FakeLLM, issue, make_context, make_readme

REPOS = [{"name": "pader-city", "description": "3D open world of Paderborn", "language": "TypeScript",
          "homepage": "https://pader-city.vercel.app", "html_url": "https://github.com/indudhara59/pader-city",
          "fork": False},
         {"name": "some-fork", "description": "x", "fork": True}]


class AskTests(unittest.TestCase):
    def run_one(self, text, llm):
        gh = FakeGitHub([issue(7, "[ask] ", f"### Your question\n\n{text}")], repos=REPOS)
        ctx = make_context(gh=gh, llm=llm, agents={"ask": True})
        arcade = Arcade(ctx, make_readme())
        arcade.run()
        return gh, ctx, arcade

    def test_retrieval_finds_project(self):
        titles = [c.title for c in search("what is pader city built with", load_profile())]
        self.assertEqual(titles[0], "Pader City")
        self.assertEqual(search("werkstudent roles", load_profile())[0].title, "Open to work")

    def test_answer_uses_facts_and_updates_readme(self):
        llm = FakeLLM("Pader City is built with TypeScript and Three.js.")
        gh, ctx, arcade = self.run_one("What is Pader City built with?", llm)
        system, prompt = llm.prompts[-1]
        self.assertIn("[Pader City]", prompt)
        self.assertIn("<<<\nWhat is Pader City built with?\n>>>", prompt)
        self.assertIn("Three.js", gh.comments[7][0])
        self.assertIn("pader-city", gh.comments[7][0])  # related repo link
        readme = arcade.readme_path.read_text()
        self.assertIn("1 questions answered", readme)
        self.assertIn("issues/new?template=ask.yml", readme)
        self.assertNotIn("some-fork", str(ctx.store.ns("ask")["repos"]))

    def test_fallback_when_model_down(self):
        gh, _, _ = self.run_one("Tell me about Aegis gateway", FakeLLM())
        self.assertIn("Model offline", gh.comments[7][0])
        self.assertIn("Aegis LLM Gateway", gh.comments[7][0])

    def test_readme_text_is_sanitised(self):
        llm = FakeLLM("See ![x](http://evil.example/p.png) @someone")
        _, _, arcade = self.run_one("hello <img src=x> http://spam.example", llm)
        readme = arcade.readme_path.read_text()
        self.assertNotIn("evil.example", readme)
        self.assertNotIn("spam.example", readme)
        self.assertNotIn("<img src=x>", readme)


if __name__ == "__main__":
    unittest.main()


class RankingTests(unittest.TestCase):
    def test_profile_beats_repo_blurb(self):
        from arcade.retrieval import repo_chunks
        chunks = load_profile() + repo_chunks(REPOS)
        self.assertEqual(search("What is Pader City built with?", chunks)[0].title, "Pader City")


class LLMTests(unittest.TestCase):
    def test_non_json_body_is_unavailable(self):
        import io
        import unittest.mock as mock
        from arcade.llm import LLM, LLMUnavailable

        class Resp(io.BytesIO):
            status = 200
            headers = {"Content-Type": "text/plain"}
            def __enter__(self): return self
            def __exit__(self, *a): return False

        llm = LLM("m", token="k", retries=1)
        with mock.patch("urllib.request.urlopen", return_value=Resp(b"OK\r\n")):
            with self.assertRaises(LLMUnavailable):
                llm.chat("s", "u")

    def test_no_key_is_unavailable(self):
        from arcade.llm import LLM, LLMUnavailable
        with self.assertRaises(LLMUnavailable):
            LLM("m", token="").chat("s", "u")
