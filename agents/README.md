# Agents

Each folder here is one agent: everything Claude reads for that job, kept out of the Python code
so it is easy to read, change and compare.

| Folder | Agent | Status |
| --- | --- | --- |
| `review/` | One-shot death review (the triage step, run on every death) | In use |
| `investigator/` | Re-reviews flagged deaths with tools and other players' points of view | In use |

## review/

| File | What it is |
| --- | --- |
| `system.md` | The coaching method: the review procedure, the fog rule, the verdict rules |
| `roles/<role>.md` | What to check for each role (top, jungle, mid, bot, support), picked from the match's `teamPosition` |
| `levels/<band>.md` | How to pitch the advice for the player's level, picked from their solo queue rank (Riot League-V4). `below_emerald.md` covers Iron to Platinum and unranked; Emerald and above get none yet. `[student] rank` in `settings.toml` overrides the rank |
| `schema.json` | The exact shape of the answer |
| `settings.toml` | Model, effort, and which frames and close-ups it is sent |

The system prompt is `system.md`, then the role file, then the level file, joined with a blank line.
Nothing is tied to one player: the role comes from the match and the level from the rank. The data sheet
also starts with the player's rank.

## investigator/

Runs only on deaths the first review flags (not high confidence, or a cause such as a gank or a
teammate mistake that your own screen can't fully explain). It uses the review folder's method, role
file, level file and answer format, plus:

| File | What it is |
| --- | --- |
| `system.md` | How to investigate: what each view means, the fair-evidence rule, when to stop |
| `tools.json` | The tools it may call: list_views, get_frames, timeline, player_state, request_pov, past_deaths (submit_review is built from `review/schema.json`) |
| `settings.toml` | Model, effort, tool-call budget, and the frames it starts with |

Extra points of view (the killer, the top other damage dealer and the nearest ally, each with their
own team's vision) are queued in `clips/<match>/pov_requests.json` and recorded the next time the
replay can open. The investigator then runs and replaces the death's review; the first review is kept
as `death_NN_triage.json`.

## Trying a variant

Copy a folder (e.g. `agents/review` to `agents/review_test`), edit the copy and run:

    .venv\Scripts\python -m leaguecoach.review --match NA1_123 --death 1 --agent agents/review_test

Each review JSON records `agent`, `role` and `prompt_version`, a short hash of the joined prompt,
schema and settings, so you can tell which version produced it.
