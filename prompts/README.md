# Prompts and review settings

Everything Claude reads when it reviews a death lives here, so you can change it without touching code.

| File | What it is |
| --- | --- |
| `review_system.md` | The coach's instructions (system prompt) |
| `review_schema.json` | The exact shape of a review Claude must return (verdict, causes, sequence, ...) |
| `settings.toml` | Model, effort, and which frames and close-ups are sent |

To try a variant, copy this folder, edit the copy and run:

    .venv\Scripts\python -m leaguecoach.review --match NA1_123 --death 1 --prompts prompts_test

Each review JSON records `prompt_version`, a short hash of these files, so you can tell which
version produced it.
