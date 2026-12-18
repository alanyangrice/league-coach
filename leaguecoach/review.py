"""Phase 2: write a coaching review of each death from its clips and the match data.

    python -m leaguecoach.review                     # every death of the most recently captured match
    python -m leaguecoach.review --match NA1_123     # a specific captured match
    python -m leaguecoach.review --death 2           # only one death
    python -m leaguecoach.review --dry-run           # build frames + prompt, don't call Claude

For each death it samples frames from the team-vision clip (sparse early, dense in the last
10 seconds) plus minimap close-ups, a smaller set from the no-fog clip, and a data sheet built from
the Riot match timeline. One request to Claude per death; the review is saved next to the clips as
death_NN_review.md (readable) and death_NN_review.json (for later phases).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

from . import config, datasheet, frames

MODEL = os.environ.get("LEAGUECOACH_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("LEAGUECOACH_EFFORT", "high")

# Frame schedules, in seconds relative to the death (the clip runs from -45 to +2).
TEAM_FULL = frames.schedule(-45, 1, coarse_step=5, fine_from=-10, fine_step=0.5)
TEAM_MINIMAP = frames.schedule(-44, 1, coarse_step=2, fine_from=-10, fine_step=1)  # a minimap "video"
TEAM_SIDES = [-20, -10, -5, 0]
TEAM_HUD = [-20, -12, -8, -6, -4, -2, -1, 0]
ALL_FULL = frames.schedule(-45, 1, coarse_step=10, fine_from=-8, fine_step=1)

CAUSES = [
    "positioning", "vision", "map awareness", "overextending", "bad trade", "fighting outnumbered",
    "objective timing", "cooldown tracking", "enemy jungler gank", "chasing a kill", "late reaction",
    "teammate mistake", "team fight execution", "greed", "other",
]

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["avoidable", "partly avoidable", "unavoidable"]},
        "headline": {"type": "string", "description": "One sentence: why you died."},
        "causes": {"type": "array", "items": {"type": "string", "enum": CAUSES}},
        "sequence": {
            "type": "array",
            "description": "What happened, in order. t is seconds relative to the death (negative = before).",
            "items": {
                "type": "object",
                "properties": {"t": {"type": "number"}, "event": {"type": "string"}},
                "required": ["t", "event"], "additionalProperties": False,
            },
        },
        "what_you_could_see": {"type": "string",
                               "description": "Threats visible to your team (team-vision frames + data) before the fight."},
        "decision_point": {
            "type": "object",
            "properties": {
                "t": {"type": "number"},
                "what_you_did": {"type": "string"},
                "better_option": {"type": "string"},
            },
            "required": ["t", "what_you_did", "better_option"], "additionalProperties": False,
        },
        "lesson": {"type": "string", "description": "One habit to take into the next game."},
        "hindsight": {"type": "string",
                      "description": "What the no-fog view adds: where hidden enemies really were. Not used for the verdict."},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "uncertain": {"type": "string", "description": "What the frames or data could not settle."},
    },
    "required": ["verdict", "headline", "causes", "sequence", "what_you_could_see", "decision_point",
                 "lesson", "hindsight", "confidence", "uncertain"],
    "additionalProperties": False,
}

SYSTEM = """You are a League of Legends coach reviewing one death of your student's from a replay.

You get three things:
1. A data sheet from Riot's match timeline: exact levels, gold, items, who dealt the damage, and \
map events around the death. Trust it for numbers.
2. TEAM-VISION frames: the replay shown with only your student's team's vision, camera on their \
champion, sparse early and dense in the final seconds, plus minimap close-ups and close-ups of \
their champion panel. This is what they could have known. In the panel close-ups, read HP and \
mana, the four abilities (a number over a dark icon is seconds of cooldown left; a bright icon \
is ready; the small number under an icon is its rank, and rank 0 means not learned yet) and the \
two summoner spells. Use them to say exactly what was up and what was down at each moment.
The minimap sequence (every 2 s, then every second for the last 10 s) shows how the map moved: \
who was visible, who went missing and where they came from.
The scoreboard side-panel close-ups show every player's level, HP, ult and summoner spells (a \
dark or swept icon is on cooldown) and respawn timers; blue team is on the left, red on the right. \
Your teammates' ults and summoners count as information you had, since you can see them in a \
real game. Enemy ult and summoner cooldowns are hindsight: in a real game you only know them if \
you saw them used in the clip, so only then may they affect the verdict.
3. NO-FOG frames of the same moments, showing every unit. This is hindsight.

Judge the death only on what the student could see or reasonably infer (team-vision frames, \
minimap, timers, enemies last seen, missing lanes). Use the no-fog frames only to explain what \
really happened, never as a reason to call a death avoidable. Something that only shows in the \
no-fog view belongs in "hindsight".

Be concrete and specific to this clip: name champions, timings, and map spots. Find the earliest \
moment where a different choice would have changed the outcome, and say what that choice was. \
If the frames do not show something clearly, say so in "uncertain" instead of guessing. Speak to \
the student directly ("you"). Keep each field short: a coach's notes, not an essay."""


def _img(path: Path) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(path.read_bytes()).decode()}}


def build_content(sheet: str, team: list[frames.Frame], minimap: list[frames.Frame],
                  allv: list[frames.Frame], hud: list[frames.Frame] = (),
                  sides: list[frames.Frame] = ()) -> list[dict]:
    c: list[dict] = [{"type": "text", "text": "DATA SHEET\n" + sheet}]
    c.append({"type": "text", "text": "\n=== TEAM-VISION FRAMES (what you could see) ==="})
    for f in team:
        c.append({"type": "text", "text": f"[TEAM VISION] t = {f.t_rel:+.1f}s (game {datasheet.mmss(f.game_s)})"})
        c.append(_img(f.path))
    c.append({"type": "text", "text": "\n=== TEAM-VISION MINIMAP SEQUENCE ==="})
    for f in minimap:
        c.append({"type": "text", "text": f"[MINIMAP] t = {f.t_rel:+.1f}s"})
        c.append(_img(f.path))
    c.append({"type": "text", "text": "\n=== YOUR CHAMPION PANEL CLOSE-UPS (HP, cooldowns, summoner spells) ==="})
    for f in hud:
        c.append({"type": "text", "text": f"[YOUR PANEL] t = {f.t_rel:+.1f}s"})
        c.append(_img(f.path))
    c.append({"type": "text", "text": "\n=== SCOREBOARD SIDE PANELS (left = blue team, right = red team) ==="})
    for f in sides:
        c.append({"type": "text", "text": f"[SIDE PANELS] t = {f.t_rel:+.1f}s"})
        c.append(_img(f.path))
    c.append({"type": "text", "text": "\n=== NO-FOG FRAMES (hindsight only, not for the verdict) ==="})
    for f in allv:
        c.append({"type": "text", "text": f"[NO FOG] t = {f.t_rel:+.1f}s (game {datasheet.mmss(f.game_s)})"})
        c.append(_img(f.path))
    c.append({"type": "text", "text": "Review this death. Return the JSON review."})
    return c


def call_claude(content: list[dict]) -> tuple[dict, dict]:
    import anthropic

    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if a safety filter declines, the API retries on a fallback model
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined this review: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Review was cut off (max_tokens).")
    text = next(b.text for b in msg.content if b.type == "text")
    u = msg.usage
    usage = {"model": msg.model, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens}
    return json.loads(text), usage


def to_markdown(r: dict, death: dict, me: dict, match_id: str, usage: dict | None) -> str:
    champ = datasheet.display_name(me["championName"])
    L = [f"# Death {death['index']} at {datasheet.mmss(death['time_s'])}: {champ}, {match_id}", ""]
    L.append(f"**Verdict: {r['verdict']}** ({r['confidence']} confidence). {r['headline']}")
    L.append("")
    L.append(f"Causes: {', '.join(r['causes'])}")
    L += ["", "## What happened"]
    L += [f"- **{s['t']:+.0f}s** {s['event']}" for s in r["sequence"]]
    L += ["", "## What you could see", r["what_you_could_see"]]
    dp = r["decision_point"]
    L += ["", f"## The decision that mattered ({dp['t']:+.0f}s)",
          f"**You:** {dp['what_you_did']}", "", f"**Better:** {dp['better_option']}"]
    L += ["", "## Take into the next game", r["lesson"]]
    L += ["", "## Hindsight (no-fog view, not part of the verdict)", r["hindsight"]]
    if r.get("uncertain"):
        L += ["", "## Not sure about", r["uncertain"]]
    clips = ", ".join(Path(c).name for c in death.get("clips", {}).values()) if isinstance(death.get("clips"), dict) \
        else ", ".join(Path(c).name for c in death.get("clips", []))
    L += ["", "---", f"Clips: {clips}"]
    if usage:
        L.append(f"Reviewed by {usage['model']} ({usage['input_tokens']} input / {usage['output_tokens']} output tokens).")
    return "\n".join(L) + "\n"


def _clip(death: dict, view: str, match_dir: Path) -> Path:
    clips = death.get("clips")
    paths = clips.values() if isinstance(clips, dict) else (clips or [])
    for p in paths:
        if Path(p).stem.endswith("_" + view):
            q = Path(p)
            return q if q.exists() else match_dir / q.name
    raise FileNotFoundError(f"No {view} clip for death {death['index']}")


def _load_raw(match_dir: Path, match_id: str, s: config.Settings) -> tuple[dict, dict]:
    mj, tj = match_dir / "match.json", match_dir / "timeline.json"
    if not (mj.exists() and tj.exists()):
        from .riot_api import RiotAPI
        api = RiotAPI(s.riot_api_key, s.region)
        mj.write_text(json.dumps(api.match(match_id)))
        tj.write_text(json.dumps(api.timeline(match_id)))
    return json.loads(mj.read_text()), json.loads(tj.read_text())


def latest_match_dir(s: config.Settings) -> Path:
    caps = sorted(s.clips_dir.glob("*/deaths.json"), key=lambda p: p.stat().st_mtime)
    if not caps:
        sys.exit("No captured matches yet. Run python -m leaguecoach.capture first.")
    return caps[-1].parent


def review_match(s: config.Settings, match_dir: Path, only: int | None = None, dry_run: bool = False,
                 force: bool = False) -> int:
    """Review each captured death in match_dir. Skips deaths already reviewed unless force. Returns count."""
    info = json.loads((match_dir / "deaths.json").read_text())
    if not info["deaths"]:
        return 0
    match, timeline = _load_raw(match_dir, info["match_id"], s)
    me = info["me"]
    work = match_dir / "frames"
    done = 0
    for d in info["deaths"]:
        if only and d["index"] != only:
            continue
        tag = f"death_{d['index']:02d}"
        if not (force or dry_run) and (match_dir / f"{tag}_review.json").exists():
            continue
        print(f"{tag} at {datasheet.mmss(d['time_s'])}: extracting frames...")
        team_clip, all_clip = _clip(d, "team", match_dir), _clip(d, "all", match_dir)
        start = d["clip_start_s"]
        team = frames.extract(team_clip, start, d["time_s"], TEAM_FULL, work)
        mini = frames.extract(team_clip, start, d["time_s"], TEAM_MINIMAP, work, kind="minimap_seq")
        sides = frames.extract(team_clip, start, d["time_s"], TEAM_SIDES, work, kind="sides")
        hud = frames.extract(team_clip, start, d["time_s"], TEAM_HUD, work, kind="hud")
        allv = frames.extract(all_clip, start, d["time_s"], ALL_FULL, work)
        sheet = datasheet.build(match, timeline, me["participantId"], d["time_s"], s.clips_dir / "_cache")
        content = build_content(sheet, team, mini, allv, hud, sides)
        (match_dir / f"{tag}_prompt.txt").write_text(
            SYSTEM + "\n\n" + "\n".join(b["text"] if b["type"] == "text" else "<image>" for b in content),
            encoding="utf-8")
        print(f"  {len(team)} team frames, {len(mini)} minimap, {len(hud)} panel, {len(sides)} side-panel close-ups, {len(allv)} no-fog frames")
        if dry_run:
            continue
        print(f"  asking {MODEL}...")
        review, usage = call_claude(content)
        (match_dir / f"{tag}_review.json").write_text(json.dumps({**review, "usage": usage}, indent=2), encoding="utf-8")
        (match_dir / f"{tag}_review.md").write_text(to_markdown(review, d, me, info["match_id"], usage), encoding="utf-8")
        print(f"  {review['verdict']}: {review['headline']}")
        print(f"  saved {tag}_review.md ({usage['input_tokens']} in / {usage['output_tokens']} out tokens)")
        done += 1
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--match", help="Match id (default: most recently captured)")
    ap.add_argument("--death", type=int, help="Only this death number")
    ap.add_argument("--dry-run", action="store_true", help="Extract frames and write the prompt, skip the API call")
    ap.add_argument("--force", action="store_true", help="Redo deaths that already have a review")
    args = ap.parse_args()
    s = config.load()
    match_dir = s.clips_dir / args.match if args.match else latest_match_dir(s)
    review_match(s, match_dir, args.death, args.dry_run, args.force or bool(args.death))


if __name__ == "__main__":
    main()
