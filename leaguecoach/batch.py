"""Phase 3 queue: find your new games and run capture + review on each, unattended.

    python -m leaguecoach.batch                 # process new games once, then exit
    python -m leaguecoach.batch --watch         # keep checking every 10 minutes
    python -m leaguecoach.batch --status        # show what has been done

Only Summoner's Rift games are processed. A game is started only when the League client is
open and idle (not in a lobby, queue, champ select or game), no replay is open, and, in watch mode,
the PC has had no keyboard or mouse input for a while, because recording takes over the screen.
State is kept in clips/_queue.json so nothing is done twice.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import config
from . import povs
from .capture import capture_match, capture_povs, game_running, recent_match_ids
from .investigate import investigate_match
from .lcu import LCU, ReplayUnavailable
from .review import review_match

IDLE_PHASES = {"None", "EndOfGame"}
SUMMONERS_RIFT = 11


def idle_seconds() -> float:
    """Seconds since the last keyboard or mouse input on this PC."""
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    lii = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
    return (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) / 1000.0


class State:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict = json.loads(path.read_text()) if path.exists() else {}

    def get(self, mid: str) -> dict:
        return self.data.get(mid, {})

    def set(self, mid: str, **kw) -> None:
        self.data[mid] = {**self.data.get(mid, {}), **kw, "updated": datetime.now().isoformat(timespec="seconds")}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2))


def client_ready(lcu: LCU) -> tuple[bool, str]:
    try:
        phase = lcu.get("/lol-gameflow/v1/gameflow-phase")
    except Exception as e:  # client closed or restarting
        return False, f"League client not reachable ({e.__class__.__name__})"
    if phase not in IDLE_PHASES:
        return False, f"client is busy ({phase})"
    if game_running():
        return False, "a game or replay is open"
    return True, "ready"


def _is_rift(match_dir: Path) -> bool:
    m = json.loads((match_dir / "match.json").read_text())
    return m["info"].get("mapId") == SUMMONERS_RIFT


def can_record(lcu: LCU, min_idle_s: float) -> tuple[bool, str]:
    ok, why = client_ready(lcu)
    if ok and min_idle_s and idle_seconds() < min_idle_s:
        ok, why = False, f"you are using the PC (idle {idle_seconds():.0f}s < {min_idle_s:.0f}s)"
    return ok, why


def investigate_pending(s: config.Settings, state: State, lcu: LCU, min_idle_s: float) -> int:
    """Second pass for flagged deaths: record their queued extra views, then run the investigator."""
    n = 0
    for mid, st in list(state.data.items()):
        if st.get("status") != "investigating":
            continue
        match_dir = s.clips_dir / mid
        if povs.pending(match_dir):
            ok, why = can_record(lcu, min_idle_s)
            if not ok:
                print(f"{mid}: extra views waiting, {why}")
                continue
            print(f"\n=== {mid}: recording extra views ===")
            try:
                capture_povs(s, lcu, match_dir)
            except Exception as e:
                traceback.print_exc()
                state.set(mid, error=f"extra views: {e}")
                continue
        print(f"\n=== {mid}: investigating flagged deaths ===")
        try:
            investigate_match(s, match_dir)
            # The investigator may have asked for more views; if so, the match comes round again.
            state.set(mid, status="investigating" if povs.pending(match_dir) else "done", error=None)
            n += 1
        except Exception as e:
            traceback.print_exc()
            state.set(mid, error=f"investigation: {e}")
    return n


def run_once(s: config.Settings, count: int, min_idle_s: float = 0, investigate: bool = True) -> int:
    state = State(s.clips_dir / "_queue.json")
    try:
        lcu = LCU(s.league_dir)
    except Exception as e:
        print(f"League client not running: {e}")
        return 0
    ids = recent_match_ids(s, lcu, count)
    processed = 0
    for mid in reversed(ids):  # oldest first
        st = state.get(mid).get("status")
        if st in ("done", "no deaths", "skipped", "unavailable", "investigating"):
            continue
        match_dir = s.clips_dir / mid
        captured = (match_dir / "deaths.json").exists() and st != "capture failed"
        if not captured:
            ok, why = can_record(lcu, min_idle_s)
            if not ok:
                print(f"{mid}: waiting, {why}")
                return processed
            print(f"\n=== {mid}: capturing ===")
            try:
                match_dir = capture_match(s, lcu, mid)
            except ReplayUnavailable as e:
                state.set(mid, status="unavailable", error=str(e))
                print(f"  {e}")
                continue
            except Exception as e:
                traceback.print_exc()
                n = state.get(mid).get("attempts", 0) + 1
                state.set(mid, status="capture failed" if n < 3 else "skipped", error=str(e), attempts=n)
                continue
            if not _is_rift(match_dir):
                state.set(mid, status="skipped", error="not Summoner's Rift")
                continue
        info = json.loads((match_dir / "deaths.json").read_text())
        if not info["deaths"]:
            state.set(mid, status="no deaths")
            continue
        state.set(mid, status="captured", deaths=len(info["deaths"]))
        print(f"\n=== {mid}: reviewing {len(info['deaths'])} deaths ===")
        try:
            review_match(s, match_dir)
            flagged = povs.plan_match(match_dir) if investigate else []
            state.set(mid, status="investigating" if flagged else "done", error=None, flagged=flagged)
            processed += 1
        except Exception as e:
            traceback.print_exc()
            state.set(mid, status="review failed", error=str(e))
    if investigate:
        processed += investigate_pending(s, state, lcu, min_idle_s)
    return processed


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=5, help="How many recent games to look at (default 5)")
    ap.add_argument("--watch", action="store_true", help="Keep running and check periodically")
    ap.add_argument("--every", type=float, default=10, help="Minutes between checks in watch mode")
    ap.add_argument("--idle", type=float, default=5, help="Watch mode: minutes without input before recording")
    ap.add_argument("--status", action="store_true", help="Show the queue state and exit")
    ap.add_argument("--no-investigate", action="store_true",
                    help="Only the one-shot review: no extra views, no investigator")
    args = ap.parse_args()
    s = config.load()

    if args.status:
        for mid, st in sorted(State(s.clips_dir / "_queue.json").data.items()):
            print(f"{mid}  {st.get('status'):15} {st.get('updated', '')}  {st.get('error') or ''}")
        return
    if not args.watch:
        n = run_once(s, args.count, investigate=not args.no_investigate)
        print(f"Processed {n} game(s).")
        return
    print(f"Watching for new games every {args.every:g} min (Ctrl+C to stop).")
    while True:
        # Riot's match list lags a minute or two behind the end of a game; the next check catches it.
        try:
            run_once(s, args.count, min_idle_s=args.idle * 60, investigate=not args.no_investigate)
        except Exception:
            traceback.print_exc()
        time.sleep(args.every * 60)


if __name__ == "__main__":
    main()
