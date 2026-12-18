"""Phase 1 capture: one clip per death, the 45 seconds before it.

Usage (League client open and signed in, no game running):
    python -m leaguecoach.capture                 # most recent game
    python -m leaguecoach.capture --match NA1_123 # a specific match
    python -m leaguecoach.capture --list          # show recent matches
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from . import config
from .lcu import LCU
from .replay_api import ReplayAPI
from .riot_api import RiotAPI, find_deaths, game_id_of


def ensure_replay_api_enabled(league_dir: Path) -> bool:
    """Set EnableReplayApi=1 in game.cfg. Returns True if the file was changed."""
    cfg = league_dir / "Config" / "game.cfg"
    text = cfg.read_text(encoding="utf-8-sig")
    if "EnableReplayApi=1" in text:
        return False
    if "EnableReplayApi=" in text:
        text = text.replace("EnableReplayApi=0", "EnableReplayApi=1")
    else:
        text = text.replace("[General]", "[General]\nEnableReplayApi=1", 1)
    cfg.with_suffix(".cfg.bak").write_text(cfg.read_text(encoding="utf-8-sig"), encoding="utf-8")
    cfg.write_text(text, encoding="utf-8")
    return True


def game_running() -> bool:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq League of Legends.exe"],
                         capture_output=True, text=True).stdout
    return "League of Legends.exe" in out


def close_game() -> None:
    subprocess.run(["taskkill", "/IM", "League of Legends.exe", "/F"], capture_output=True)


def fmt(t: float) -> str:
    return f"{int(t // 60):02d}-{int(t % 60):02d}"


def open_replay(s: config.Settings, lcu: LCU, match: dict, game_id: int, out: Path):
    """Download and open the replay of one game. Returns (ReplayAPI, playback info, live players)."""
    if game_running():
        raise SystemExit("A League game or replay is already open. Close it and run again.")
    if ensure_replay_api_enabled(s.league_dir):
        print("Turned on the Replay API in game.cfg (backup saved as game.cfg.bak).")
    if not lcu.replay_state(game_id):
        info = match["info"]
        lcu.register_game(game_id, info.get("gameVersion", ""), int(info.get("queueId", 0)),
                          int(info.get("gameEndTimestamp", 0)), info.get("gameType", "MATCHED_GAME"))
        time.sleep(2)
    lcu.ensure_downloaded(game_id)
    print("Launching replay ...")
    lcu.watch(game_id)
    rp = ReplayAPI()
    pb = rp.wait_until_ready()
    print(f"Replay loaded, length {pb['length']:.0f}s")
    time.sleep(3)
    spec = rp.openapi()
    if spec:
        (out / "replay_openapi.json").write_text(json.dumps(spec, indent=2))
    return rp, pb, rp.live_players() or []


def player_keys(players: list[dict], champion: str) -> tuple[str | None, str | None]:
    """Replay hotkeys for one champion: (camera follow key, that player's own team's fog key)."""
    c = champion.lower()
    live = next((p for p in players if p.get("championName", "").lower() == c
                 or p.get("rawChampionName", "").lower().endswith(c)), None)
    if not live:
        return None, None
    team = [p for p in players if p.get("team") == live.get("team")]
    slot = team.index(live)
    follow = ("12345" if live.get("team") == "ORDER" else "qwert")[slot]
    return follow, ("f1" if live.get("team") == "ORDER" else "f2")


def record_clip(rp: ReplayAPI, s: config.Settings, start: float, end: float, final: Path,
                follow_key: str | None, fog_key: str | None) -> str | None:
    """Record one clip to `final`, or reuse it if an earlier run already did. Returns the file name."""
    if final.exists() and final.stat().st_size > 1_000_000:
        print(f"    already recorded ({final.name})")   # resuming after a crash
        return final.name
    t0 = time.time()
    try:
        clip = rp.record(start, end, final.parent, s.fps, follow_key=follow_key, fog_key=fog_key)
    except Exception:
        close_game()   # replay crashed or was closed; the next run resumes from here
        raise
    if not clip:
        print(f"    NO FILE PRODUCED for {final.name}")
        return None
    if final.exists():
        final.unlink()
    clip.rename(final)
    print(f"    saved {final.name} ({time.time() - t0:.0f}s)")
    return final.name


def capture_povs(s: config.Settings, lcu: LCU, match_dir: Path) -> int:
    """Record the extra points of view queued in pov_requests.json (see leaguecoach/povs.py).

    Each one follows another player with that player's own team's vision, over the same window
    as the death clip. Returns how many were recorded."""
    from . import povs
    reqs = povs.pending(match_dir)
    if not reqs:
        return 0
    info = json.loads((match_dir / "deaths.json").read_text())
    match = json.loads((match_dir / "match.json").read_text())
    by_index = {d["index"]: d for d in info["deaths"]}
    rp, pb, players = open_replay(s, lcu, match, game_id_of(info["match_id"]), match_dir)
    rp.set_view(fog_of_war=True)
    n = 0
    try:
        for r in reqs:
            d = by_index[r["death"]]
            follow, fog = player_keys(players, r["champion"])
            if not follow:
                povs.mark(match_dir, r, status="not found")
                continue
            start, end = d["clip_start_s"], d.get("clip_end_s") or d["time_s"] + s.post_death_seconds
            print(f"  death {d['index']}: {r['champion']}'s view ({r['reason']})")
            final = match_dir / f"death_{d['index']:02d}_{fmt(d['time_s'])}_pov_{r['champion']}.webm"
            name = record_clip(rp, s, start, end, final, follow, fog)
            povs.mark(match_dir, r, status="recorded" if name else "failed", file=name)
            n += bool(name)
    finally:
        close_game()
    return n


def recent_match_ids(s: config.Settings, lcu: LCU, count: int = 10) -> list[str]:
    """Your most recent match ids, newest first."""
    if s.riot_api_key:
        api = RiotAPI(s.riot_api_key, s.region)
        puuid = api.puuid(s.riot_id) if s.riot_id else lcu.current_puuid()
        return api.match_ids(puuid, count)
    return [f"{s.platform.upper()}_{g}" for g in lcu.recent_game_ids(count)]


def load_match(s: config.Settings, lcu: LCU, match_id: str | None, list_only: bool):
    if s.riot_api_key:
        api = RiotAPI(s.riot_api_key, s.region)
        puuid = api.puuid(s.riot_id) if s.riot_id else lcu.current_puuid()
        ids = api.match_ids(puuid, 10)
        if list_only:
            for mid in ids:
                m = api.match(mid)["info"]
                me = next(p for p in m["participants"] if p["puuid"] == puuid)
                print(f"{mid}  {m['gameMode']:10} {me['championName']:12} "
                      f"{me['kills']}/{me['deaths']}/{me['assists']}  v{m['gameVersion']}")
            sys.exit(0)
        match_id = match_id or ids[0]
        match, timeline = api.match(match_id), api.timeline(match_id)
        return match_id, game_id_of(match_id), puuid, match, timeline, "riot-api"

    from .lcu_match import match_and_timeline
    print("No RIOT_API_KEY set: reading match data from the League client instead.")
    puuid = lcu.current_puuid()
    if list_only:
        print("\n".join(map(str, lcu.recent_game_ids(10))))
        sys.exit(0)
    game_id = game_id_of(match_id) if match_id else lcu.recent_game_ids(1)[0]
    match, timeline = match_and_timeline(lcu, game_id)
    return f"{s.platform.upper()}_{game_id}", game_id, puuid, match, timeline, "lcu"


def capture_match(s: config.Settings, lcu: LCU, match_id: str | None = None, keep_open: bool = False) -> Path:
    """Record team-vision and no-fog clips for every death in one match. Returns the match folder."""
    match_id, game_id, puuid, match, timeline, source = load_match(s, lcu, match_id, False)
    me, deaths = find_deaths(match, timeline, puuid)
    print(f"{match_id}: {me['championName']} (team {me['teamId']}), {len(deaths)} deaths [{source}]")
    out = s.clips_dir / match_id
    out.mkdir(parents=True, exist_ok=True)
    # Keep the raw match data next to the clips; the review step builds its data sheet from it.
    (out / "match.json").write_text(json.dumps(match))
    (out / "timeline.json").write_text(json.dumps(timeline))
    if not deaths:
        (out / "deaths.json").write_text(json.dumps({
            "match_id": match_id, "source": source, "me": me, "deaths": []}, indent=2))
        return out

    rp, pb, players = open_replay(s, lcu, match, game_id, out)
    follow_key, fog_key = player_keys(players, me["championName"])
    print(f"Camera follows {me['championName']} with key {follow_key!r}"
          if follow_key else "WARNING: could not find your champion in the replay; using directed camera")
    rp.set_view(fog_of_war=True)

    results = []
    for d in deaths:
        start = max(0.0, d.time_s - s.pre_death_seconds)
        end = min(pb["length"], d.time_s + s.post_death_seconds)
        print(f"  death {d.index} at {fmt(d.time_s)} (killer {d.killer}) -> recording {fmt(start)}..{fmt(end)}")
        clips = {}
        # "team": what you could see (your team's fog) - the basis for judging the decision.
        # "all":  no team restriction (both teams' vision) - what actually happened.
        for view, fk in (("team", fog_key), ("all", "f3")):
            final = out / f"death_{d.index:02d}_{fmt(d.time_s)}_{view}.webm"
            print(f"    {view}:")
            clips[view] = record_clip(rp, s, start, end, final, follow_key, fk)
        results.append({**d.to_dict(), "clips": clips, "clip_start_s": start, "clip_end_s": end})

    (out / "deaths.json").write_text(json.dumps({
        "match_id": match_id, "source": source, "me": me, "camera_follow_key": follow_key,
        "deaths": results,
    }, indent=2))
    print(f"Done. Clips in {out}")
    if not keep_open:
        close_game()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", help="Match id like NA1_5123456789 (default: most recent)")
    ap.add_argument("--list", action="store_true", help="List recent matches and exit")
    ap.add_argument("--keep-open", action="store_true", help="Leave the replay open when done")
    args = ap.parse_args()
    s = config.load()
    lcu = LCU(s.league_dir)
    if args.list:
        load_match(s, lcu, None, True)
    capture_match(s, lcu, args.match, args.keep_open)


if __name__ == "__main__":
    main()
