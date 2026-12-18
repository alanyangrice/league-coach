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

AGENTS_DIR = config.ROOT / "agents"
DEFAULT_AGENT = AGENTS_DIR / "review"


ROLE_FILES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "mid", "BOTTOM": "bot", "UTILITY": "support"}
# Solo queue tier -> level file in agents/<agent>/levels/. Emerald and above have none yet.
LEVEL_FILES = {t: "below_emerald" for t in ("IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM", "UNRANKED")}
DIVISIONS = {"1": "I", "2": "II", "3": "III", "4": "IV"}


def normalize_rank(text: str) -> str:
    """ "Gold 4", "gold iv", "GOLD IV" -> "GOLD IV"; "unranked" -> "UNRANKED"."""
    parts = text.strip().upper().split()
    if len(parts) >= 2:
        parts[1] = DIVISIONS.get(parts[1], parts[1])
    return " ".join(parts[:2])


def student_rank(s: config.Settings, match_dir: Path, match: dict, participant: dict,
                 agent_dir: Path | None = None) -> str | None:
    """The player's solo queue rank: the override in settings.toml, else the one saved with the
    match, else looked up now from Riot's League-V4 API (and saved). None if it can't be found."""
    import tomllib
    folder = Path(agent_dir or os.environ.get("LEAGUECOACH_AGENT") or DEFAULT_AGENT)
    cfg = tomllib.loads((folder / "settings.toml").read_text(encoding="utf-8"))
    override = (cfg.get("student", {}).get("rank") or "").strip()
    if override:
        return normalize_rank(override)
    info_p = match_dir / "deaths.json"
    info = json.loads(info_p.read_text())
    if info.get("rank"):
        return info["rank"]
    if not (s.riot_api_key and participant.get("puuid")):
        return None
    try:
        from .riot_api import RiotAPI
        rank = RiotAPI(s.riot_api_key, s.region).solo_rank(participant["puuid"], s.platform)
    except Exception as e:  # no key, expired key, network: review without a level file
        print(f"  could not look up the solo queue rank ({e.__class__.__name__}); no level file")
        return None
    info["rank"] = rank   # rank at review time; close to the rank the game was played at
    info_p.write_text(json.dumps(info, indent=2))
    return rank


def lesson_text(lesson) -> str:
    """Reviews written before the trigger/action lesson stored a plain sentence."""
    return f"When {lesson['trigger'].rstrip('.')}: {lesson['action']}" if isinstance(lesson, dict) else str(lesson)


def rank_line(rank: str | None) -> str:
    if not rank:
        return "Student's solo queue rank: unknown\n"
    tier, _, div = rank.partition(" ")
    return f"Student's solo queue rank: {tier.title()} {div}".rstrip() + "\n"


class Agent:
    """One agent's instructions, output schema and settings, read from its folder under agents/ (see agents/README.md).

    The system prompt is system.md, then roles/<role>.md for the player's position (if any),
    then levels/<band>.md for the player's solo queue rank (if there is one for that rank)."""

    def __init__(self, folder: Path | None = None, position: str | None = None, rank: str | None = None):
        import hashlib
        import tomllib
        self.dir = Path(folder or os.environ.get("LEAGUECOACH_AGENT") or DEFAULT_AGENT)
        self.role = ROLE_FILES.get((position or "").upper())
        parts = [(self.dir / "system.md").read_text(encoding="utf-8").strip()]
        role_file = self.dir / "roles" / f"{self.role}.md"
        if self.role and role_file.exists():
            parts.append(role_file.read_text(encoding="utf-8").strip())
        else:
            self.role = None
        self.rank = rank
        self.level = LEVEL_FILES.get((rank or "").split(" ")[0]) if rank else None
        level_file = self.dir / "levels" / f"{self.level}.md"
        if self.level and level_file.exists():
            parts.append(level_file.read_text(encoding="utf-8").strip())
        else:
            self.level = None
        self.system = "\n\n".join(parts)
        self.schema = json.loads((self.dir / "schema.json").read_text(encoding="utf-8"))
        settings_text = (self.dir / "settings.toml").read_text(encoding="utf-8")
        cfg = tomllib.loads(settings_text)
        self.model = os.environ.get("LEAGUECOACH_MODEL") or cfg["model"]["name"]
        self.effort = os.environ.get("LEAGUECOACH_EFFORT") or cfg["model"]["effort"]
        self.max_tokens = int(cfg["model"].get("max_tokens", 32000))
        self.times = {name: self._times(spec) for name, spec in cfg["frames"].items()}
        h = hashlib.sha256()
        for part in (self.system, json.dumps(self.schema, sort_keys=True), settings_text):
            h.update(part.encode())
        self.version = h.hexdigest()[:10]

    @staticmethod
    def _times(spec: dict) -> list[float]:
        if "times" in spec:
            return [float(t) for t in spec["times"]]
        return frames.schedule(spec["start"], spec["end"], coarse_step=spec["coarse_step"],
                               fine_from=spec["fine_from"], fine_step=spec["fine_step"])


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


def call_claude(content: list[dict], P: Agent) -> tuple[dict, dict]:
    import anthropic

    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model=P.model,
        max_tokens=P.max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if a safety filter declines, the API retries on a fallback model
        thinking={"type": "adaptive"},
        output_config={"effort": P.effort, "format": {"type": "json_schema", "schema": P.schema}},
        system=P.system,
        messages=[{"role": "user", "content": content}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined this review: {msg.stop_details}")
    if msg.stop_reason == "max_tokens":
        raise RuntimeError("Review was cut off (max_tokens).")
    text = next(b.text for b in msg.content if b.type == "text")
    u = msg.usage
    usage = {"model": msg.model, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "agent": P.dir.name, "role": P.role, "rank": P.rank, "level": P.level, "prompt_version": P.version}
    return json.loads(text), usage


def to_markdown(r: dict, death: dict, me: dict, match_id: str, usage: dict | None) -> str:
    champ = datasheet.display_name(me["championName"])
    L = [f"# Death {death['index']} at {datasheet.mmss(death['time_s'])}: {champ}, {match_id}", ""]
    L.append(f"**Verdict: {r['verdict']}** ({r['confidence']} confidence). {r['headline']}")
    L.append("")
    if r.get("primary_cause"):
        L.append(f"Main cause: {r['primary_cause']}" + (f" (also {', '.join(r['causes'])})" if r["causes"] else "")
                 + (f". Error: {r['error_type']}." if r.get("error_type") else ""))
    else:
        L.append(f"Causes: {', '.join(r['causes'])}")
    if r.get("info_state"):
        i = r["info_state"]
        L += ["", f"## What you knew ({i['t']:+.0f}s)",
              f"- Enemy jungler last seen: {i['enemy_jungler_last_seen']}", f"- Missing: {i['enemies_missing']}",
              f"- Flash up: {i['flash_up']}", f"- Allies in reach: {i['allies_in_reach']}", f"- Wave: {i['wave']}"]
    L += ["", "## What happened"]
    L += [f"- **{s['t']:+.0f}s** {s['event']}" for s in r["sequence"]]
    L += ["", "## What you could see", r["what_you_could_see"]]
    dp = r["decision_point"]
    L += ["", f"## The decision that mattered ({dp['t']:+.0f}s)",
          f"**You:** {dp['what_you_did']}", "", f"**Better:** {dp['better_option']}"]
    if r.get("execution"):
        L += ["", "## In the fight", r["execution"]]
    if r.get("death_value"):
        v = r["death_value"]
        L += ["", f"## Was it worth it? {v['worth_it']}", f"Enemy got: {v['enemy_gained']}", "", f"Your team got: {v['team_gained']}"]
    if r.get("role_checks"):
        L += ["", "## Role checks"] + [f"- **{c['check']}** {c['finding']}" for c in r["role_checks"]]
    L += ["", "## Take into the next game", lesson_text(r["lesson"])]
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
                 force: bool = False, agent: Path | None = None) -> int:
    """Review each captured death in match_dir. Skips deaths already reviewed unless force. Returns count."""
    info = json.loads((match_dir / "deaths.json").read_text())
    if not info["deaths"]:
        return 0
    match, timeline = _load_raw(match_dir, info["match_id"], s)
    me = info["me"]
    work = match_dir / "frames"
    part = next((x for x in match["info"]["participants"] if x["participantId"] == me["participantId"]), {})
    rank = student_rank(s, match_dir, match, part, agent)
    P = Agent(agent, part.get("teamPosition"), rank)
    print(f"Agent {P.dir.name}: role {P.role or 'none'}, rank {rank or 'unknown'}, level {P.level or 'none'}")
    T = P.times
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
        team = frames.extract(team_clip, start, d["time_s"], T["team_full"], work)
        mini = frames.extract(team_clip, start, d["time_s"], T["team_minimap"], work, kind="minimap_seq")
        sides = frames.extract(team_clip, start, d["time_s"], T["team_sides"], work, kind="sides")
        hud = frames.extract(team_clip, start, d["time_s"], T["team_hud"], work, kind="hud")
        allv = frames.extract(all_clip, start, d["time_s"], T["all_full"], work)
        sheet = rank_line(rank) + datasheet.build(match, timeline, me["participantId"], d["time_s"], s.clips_dir / "_cache")
        content = build_content(sheet, team, mini, allv, hud, sides)
        (match_dir / f"{tag}_prompt.txt").write_text(
            P.system + "\n\n" + "\n".join(b["text"] if b["type"] == "text" else "<image>" for b in content),
            encoding="utf-8")
        print(f"  {len(team)} team frames, {len(mini)} minimap, {len(hud)} panel, {len(sides)} side-panel close-ups, {len(allv)} no-fog frames")
        if dry_run:
            continue
        print(f"  asking {P.model} (agent {P.dir.name}, role {P.role or 'none'}, {P.version})...")
        review, usage = call_claude(content, P)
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
    ap.add_argument("--agent", type=Path, help="Use another agent folder (default: agents/review)")
    args = ap.parse_args()
    s = config.load()
    match_dir = s.clips_dir / args.match if args.match else latest_match_dir(s)
    review_match(s, match_dir, args.death, args.dry_run, args.force or bool(args.death), args.agent)


if __name__ == "__main__":
    main()
