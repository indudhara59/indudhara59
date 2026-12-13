# Neural Arcade — agent engine

The AI agents on this profile run on GitHub: issues are the chat window,
GitHub Actions is the server and the repository is the database. The model is
an open LLM on Groq's free tier, reached with one Actions secret
(`GROQ_API_KEY`). No servers and no paid plans.

```
Visitor clicks a button in README
        │
        ▼
Issue form ──► issues:opened ──► Neural Arcade workflow (python -m arcade run)
                                   │
                                   ├─ 1. Router        title prefix / label → agent
                                   ├─ 2. Quota         per-player and global daily limits
                                   ├─ 3. Aegis Guard   rule scan + model second opinion
                                   ├─ 4. Agent         Llama 3.3 70B on Groq (OpenAI-compatible API)
                                   ├─ 5. Output filter no images, mentions, secrets or markup
                                   ├─ 6. Reply         comment + close the issue
                                   └─ 7. Render        redraw README blocks, commit state
```

## Layout

| Path | Purpose |
|---|---|
| `config.json` | Switches and limits. Set `"enabled": false` to pause every agent. |
| `engine.py` | One run: ticks, routes issues, enforces quota, guards, replies, redraws. |
| `guard.py` | Aegis Guard input firewall. |
| `llm.py` | OpenAI-compatible model client with retries and JSON mode. |
| `sanitize.py` | Makes untrusted text safe for comments and the README. |
| `agents/` | One module per agent. |
| `data/state.json` | Agent memory, counters and leaderboards (written by the workflow). |

## Safety model

- Visitor text is untrusted data. It is screened before any agent sees it, wrapped
  in delimiters inside prompts, and never interpolated into a shell command.
- Agents have no tools: they can only produce text. The workflow, not the
  model, decides what is committed (`README.md` and `arcade/data/` only).
- Everything published is passed through `sanitize.py`: no links or images in
  the README, no `@mentions`, no token-shaped strings.
- Blocked messages are counted by category; the attack text itself is never stored.
- Every player has a daily turn limit and the whole arcade has a global cap, so
  the free model quota cannot be drained.
- If the model is unavailable, every agent falls back to a deterministic answer.

## Setup

Add a repository secret named `GROQ_API_KEY` (Settings → Secrets and variables →
Actions). Without it the agents still run, using their offline answers.

## Run locally

```bash
python -m unittest discover -s tests   # tests, standard library only
python -m arcade render                # redraw README blocks from state
GROQ_API_KEY=... GITHUB_TOKEN=... GITHUB_REPOSITORY=indudhara59/indudhara59 python -m arcade run
python -m arcade ping                  # check the model connection
```
