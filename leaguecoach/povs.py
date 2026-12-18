"""Extra points of view: which deaths get them, whose, and the queue of recordings.

A death is flagged for investigation when the one-shot review (triage) is unsure, or its cause
points at something your own screen can't fully explain (a gank from fog, a teammate, a fight
you were outnumbered in). For a flagged death we queue three recordings: the killer, the top
other contributor to the kill, and the ally nearest to you, each with their own team's vision.
The queue lives in clips/<match>/pov_requests.json; capture.capture_povs() records it the next
time the replay can be opened, and the investigator agent can add to it with request_pov.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

FLAG_CAUSES = {"enemy jungler gank", "teammate mistake", "fighting outnumbered", "team fight execution",
               "jungle tracking", "map awareness"}
MAX_AUTO_POVS = 3


def should_investigate(review: dict) -> tuple[bool, str]:
    if review.get("confidence") != "high":
        return True, f"triage confidence {review.get('confidence')}"
    causes = {review.get("primary_cause"), *review.get("causes", [])}
    hit = sorted(c for c in causes & FLAG_CAUSES if c)
    if hit:
        return True, "cause: " + ", ".join(hit)
    return False, ""


def _path(match_dir: Path) -> Path:
    return match_dir / "pov_requests.json"


def load(match_dir: Path) -> list[dict]:
    p = _path(match_dir)
    return json.loads(p.read_text()) if p.exists() else []


def save(match_dir: Path, reqs: list[dict]) -> None:
    _path(match_dir).write_text(json.dumps(reqs, indent=2))


def pending(match_dir: Path) -> list[dict]:
    return [r for r in load(match_dir) if r["status"] == "pending"]


def add(match_dir: Path, death: int, champion: str, reason: str, by: str) -> dict:
    """Queue one recording. A champion already queued or recorded for this death is not added twice."""
    reqs = load(match_dir)
    for r in reqs:
        if r["death"] == death and r["champion"].lower() == champion.lower() and r["status"] in ("pending", "recorded"):
            return r
    r = {"death": death, "champion": champion, "reason": reason, "by": by, "status": "pending",
         "file": None, "added": datetime.now().isoformat(timespec="seconds")}
    save(match_dir, reqs + [r])
    return r


def mark(match_dir: Path, req: dict, **kw) -> None:
    reqs = load(match_dir)
    for r in reqs:
        if r["death"] == req["death"] and r["champion"] == req["champion"] and r["status"] == "pending":
            r.update(kw)
    save(match_dir, reqs)


def recorded(match_dir: Path, death: int) -> dict[str, str]:
    """Champion -> clip file, for the extra views already recorded for one death."""
    return {r["champion"]: r["file"] for r in load(match_dir)
            if r["death"] == death and r["status"] == "recorded" and r.get("file")}


def choose(match: dict, timeline: dict, my_pid: int, death: dict) -> list[tuple[str, str]]:
    """(champion key, reason) for the default extra views of one death."""
    parts = {p["participantId"]: p for p in match["info"]["participants"]}
    me = parts[my_pid]
    out: list[tuple[str, str]] = [(death["killer"], "killer")]
    # The enemy who did the most damage to you, other than the killer.
    dmg: dict[str, int] = {}
    for h in death.get("damage_received", []):
        if h["source"] != death["killer"]:
            dmg[h["source"]] = dmg.get(h["source"], 0) + h["physical"] + h["magic"] + h["true"]
    enemies = {p["championName"] for p in parts.values() if p["teamId"] != me["teamId"]}
    helper = max((c for c in dmg if c in enemies), key=dmg.get, default=None)
    helper = helper or next((a for a in death.get("assisters", []) if a != death["killer"]), None)
    if helper:
        out.append((helper, "top damage after the killer"))
    # The ally nearest to you in the timeline snapshot closest to the death.
    frames = timeline["info"]["frames"]
    fr = min(frames, key=lambda f: abs(f["timestamp"] / 1000 - death["time_s"]))["participantFrames"]
    pos = death.get("position") or fr[str(my_pid)].get("position")
    if pos:
        allies = [p for pid, p in parts.items() if p["teamId"] == me["teamId"] and pid != my_pid]

        def dist(p):
            q = fr[str(p["participantId"])].get("position") or {"x": 1e9, "y": 1e9}
            return math.hypot(q["x"] - pos["x"], q["y"] - pos["y"])
        if allies:
            out.append((min(allies, key=dist)["championName"], "nearest ally"))
    return out[:MAX_AUTO_POVS]


def plan_match(match_dir: Path) -> list[int]:
    """After triage: queue extra views for every flagged death. Returns the flagged death indexes."""
    info = json.loads((match_dir / "deaths.json").read_text())
    match = json.loads((match_dir / "match.json").read_text())
    timeline = json.loads((match_dir / "timeline.json").read_text())
    flagged = []
    for d in info["deaths"]:
        rp = match_dir / f"death_{d['index']:02d}_review.json"
        if not rp.exists():
            continue
        review = json.loads(rp.read_text())
        if review.get("mode") == "investigated":
            continue
        yes, why = should_investigate(review)
        if not yes:
            continue
        flagged.append(d["index"])
        for champ, reason in choose(match, timeline, info["me"]["participantId"], d):
            add(match_dir, d["index"], champ, f"{reason} ({why})", by="triage")
    return flagged
