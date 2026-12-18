# Agents

Each folder here is one agent: everything Claude reads for that job, kept out of the Python code
so it is easy to read, change and compare.

| Folder | Agent | Status |
| --- | --- | --- |
| `review/` | One-shot death review (the triage step) | In use |
| `investigator/` | Agentic investigation with tools and extra POVs | Planned |

Each agent folder holds:

| File | What it is |
| --- | --- |
| `system.md` | The agent's instructions (system prompt) |
| `schema.json` | The exact shape of the answer it must return |
| `settings.toml` | Model, effort, and which frames and close-ups it is sent |
| `tools.yaml` | Tools it may call (agents with tools only) |

To try a variant, copy a folder (e.g. `agents/review` to `agents/review_test`), edit the copy and run:

    .venv\Scripts\python -m leaguecoach.review --match NA1_123 --death 1 --agent agents/review_test

Each review JSON records `agent` and `prompt_version`, a short hash of that folder's files, so you can
tell which version produced it.
