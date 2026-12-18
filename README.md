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
