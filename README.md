# League Coach

Post-game death review for League of Legends. Phase 1 is the capture prototype: for one of your
recent games it finds your deaths in the Riot Match-V5 timeline, has the League client download and
open the replay, and uses the game's local Replay API to record one clip per death covering the
45 seconds before it, camera locked on your champion.

Only official interfaces are used: the Riot API, the League client's local API, and the in-game
Replay API. No game memory reading and no .rofl decoding.

## Setup (Windows, where League is installed)

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env   # then add your Riot API key and Riot ID
```

Without a Riot API key the tool falls back to the match history the League client itself reports.

## Run

Open the League client and sign in, with no game running. Then:

```powershell
.venv\Scripts\python -m leaguecoach.capture --list
.venv\Scripts\python -m leaguecoach.capture            # most recent game
.venv\Scripts\python -m leaguecoach.capture --match NA1_5123456789
```

Clips land in `clips/<match id>/death_NN_MM-SS.webm`, with `deaths.json` describing each death
(killer, assisters, damage taken) and a check of whether the Live Client Data feed reports kills
during replay playback.

The first run sets `EnableReplayApi=1` in `Config/game.cfg` (a backup is kept as `game.cfg.bak`).
Replays only play on the patch they were recorded on, and downloads are capped at 50 a day.

## Phase 2: death reviews

After a capture, run:

    .venv\Scripts\python -m leaguecoach.review            # latest captured match, every death
    .venv\Scripts\python -m leaguecoach.review --death 2  # one death
    .venv\Scripts\python -m leaguecoach.review --dry-run  # frames + prompt only, no API call

Needs `ANTHROPIC_API_KEY` in `.env`. For each death it sends Claude 30 team-vision frames (every 5 s,
then every 0.5 s for the last 10 s), 8 minimap close-ups, 14 no-fog frames and a data sheet from the
Riot timeline. The verdict is judged only on what your team could see; the no-fog view goes in a
separate hindsight section. Output: `clips/<match>/death_NN_review.md` and `.json`.
Cost is about 70k input tokens per death (roughly $0.35 on claude-opus-5-5).
The prompt, review schema, model and frame settings live in `agents/review/` (see agents/README.md); `--agent <folder>` tries a variant.

## Phase 3: automatic queue and review page

    start_coach.bat                                        # page + background queue, both at once
    .venv\Scripts\python -m leaguecoach.web                # review page at http://127.0.0.1:8765
    .venv\Scripts\python -m leaguecoach.batch              # capture + review new games once
    .venv\Scripts\python -m leaguecoach.batch --watch      # keep checking every 10 minutes
    .venv\Scripts\python -m leaguecoach.batch --status     # what has been processed

The queue looks at your last 5 games, skips anything already done (state in `clips/_queue.json`),
and only records when the client is idle (not in lobby, queue, champ select or a game) and, in
watch mode, the PC has had no input for 5 minutes (`--idle`). Non-Rift games and replays from an
old patch are skipped.

On the page: pick a game, pick a death, switch between your team's vision and no fog (V), click
any line of the review to jump the clip there, and save whether you agree with the verdict, your
tags and notes (stored in `clips/<match>/notes.json`).

### Changing the review page

The page is React + TypeScript + Tailwind + shadcn/ui in `web/`, built with Vite into
`leaguecoach/webui/`. The build is committed, so using the coach needs no Node.js. To change it
(Node 20+):

    cd web
    npm install
    npm run dev      # live page at http://localhost:5173, talks to the Python server on 8765
    npm run build    # writes leaguecoach/webui; commit it

Design rules (colors, type, layout per window size) are in `web/DESIGN.md`, and
`.claude/skills/frontend-design` is Anthropic's front-end design skill that Claude follows when
editing the page. Screenshots at phone, tablet, laptop and ultrawide sizes are in `docs/screenshots/`.
