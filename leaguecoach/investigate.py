"""The investigator: re-review a flagged death with tools, looking at what it needs.

    python -m leaguecoach.investigate --match NA1_123 --death 2     # one death
    python -m leaguecoach.investigate --match NA1_123                # every flagged death in a game

It starts from the one-shot review (kept as death_NN_triage.json), a small set of frames and the
data sheet, then calls tools that cut frames from any recorded view (yours, no-fog, or other
players' points of view from pov_requests.json), read the Riot timeline, and queue more views.
It ends with submit_review, which must cite at least one fact your student could see; the result
replaces death_NN_review.json and keeps a log of every tool call.

The agent's instructions and tools are in agents/investigator/ (plus agents/review for the
coaching method, answer format and role files). The loop is written out by hand (same SDK as the
Tool Runner) so it can enforce the tool budget and send back a submission that rests on hindsight.
"""
from __future__ import annotations

import argparse
import base64
import copy
import json
import math
import os
import shutil
import tomllib
from pathlib import Path

from . import config, datasheet, frames, povs
from .review import AGENTS_DIR, Agent, _clip, _load_raw, rank_line, student_rank, to_markdown

INVESTIGATOR = AGENTS_DIR / "investigator"
FAIR = ["my_team_view", "my_minimap", "my_panel", "scoreboard", "visible_event"]
HINDSIGHT = ["no_fog", "enemy_view", "ally_view", "hidden_data"]
CROP_KIND = {"full": "full", "minimap": "minimap", "hud": "hud", "sides": "sides"}


def _img(path: Path) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(path.read_bytes()).decode()}}


class Investigation:
    def __init__(self, s: config.Settings, match_dir: Path, death_index: int):
        self.s, self.dir = s, match_dir
        self.info = json.loads((match_dir / "deaths.json").read_text())
        self.match, self.timeline = _load_raw(match_dir, self.info["match_id"], s)
        self.me = self.info["me"]
        self.death = next(d for d in self.info["deaths"] if d["index"] == death_index)
        self.tag = f"death_{death_index:02d}"
        self.parts = {p["participantId"]: p for p in self.match["info"]["participants"]}
        mine = self.parts[self.me["participantId"]]
        self.rank = student_rank(s, match_dir, self.match, mine)
        self.review_agent = Agent(None, mine.get("teamPosition"), self.rank)
        cfg = tomllib.loads((INVESTIGATOR / "settings.toml").read_text(encoding="utf-8"))
        self.cfg = cfg
        self.model = os.environ.get("LEAGUECOACH_MODEL") or cfg["model"]["name"]
        self.effort = os.environ.get("LEAGUECOACH_EFFORT") or cfg["model"]["effort"]
        self.system = self.review_agent.system + "\n\n" + (INVESTIGATOR / "system.md").read_text(encoding="utf-8").strip()
        self.tools = json.loads((INVESTIGATOR / "tools.json").read_text(encoding="utf-8"))
        self.tools.append(self._submit_tool())
        for t in self.tools:
            t["strict"] = True
        self.work = match_dir / "frames" / "agent"
        self.log: list[dict] = []
        self.calls = 0

    # ---------- views ----------
    def views(self) -> dict[str, Path]:
        v = {"me_team": _clip(self.death, "team", self.dir)}
        try:
            v["me_nofog"] = _clip(self.death, "all", self.dir)
        except FileNotFoundError:
            pass
        for champ, f in povs.recorded(self.dir, self.death["index"]).items():
            if (self.dir / f).exists():
                v[champ] = self.dir / f
        return v

    def _side(self, champ: str) -> str:
        p = next((p for p in self.parts.values() if p["championName"].lower() == champ.lower()), None)
        if not p:
            return "unknown"
        return "you" if p["participantId"] == self.me["participantId"] else (
            "ally" if p["teamId"] == self.me["teamId"] else "enemy")

    # ---------- tools ----------
    def t_list_views(self, _):
        lines = ["me_team: your student's screen, their team's vision (counts for the verdict)",
                 "me_nofog: same camera, no fog (hindsight)" if "me_nofog" in self.views() else ""]
        for champ in self.views():
            if champ not in ("me_team", "me_nofog"):
                lines.append(f"{champ}: {datasheet.display_name(champ)}'s own screen, {self._side(champ)} team vision (hindsight)")
        queued = [r for r in povs.pending(self.dir) if r["death"] == self.death["index"]]
        if queued:
            lines.append("Queued, not recorded yet: " + ", ".join(r["champion"] for r in queued))
        return "\n".join(x for x in lines if x)

    def t_get_frames(self, a):
        views = self.views()
        key = a["view"] if a["view"] in views else next((k for k in views if k.lower() == a["view"].lower()
                                                         or datasheet.display_name(k).lower() == a["view"].lower()), None)
        if not key:
            return f"No recorded view called {a['view']!r}. Recorded: {', '.join(views)}.", True
        lo, hi = max(-46.0, min(a["from_s"], a["to_s"])), min(3.0, max(a["from_s"], a["to_s"]))
        step = max(0.5, a["every_s"])
        n = min(int(self.cfg["budget"]["max_frames_per_call"]), int((hi - lo) / step) + 1)
        times = [round(lo + i * step, 2) for i in range(n)]
        got = frames.extract(views[key], self.death["clip_start_s"], self.death["time_s"], times,
                             self.work / f"{self.calls:02d}", kind=CROP_KIND[a["crop"]])
        if not got:
            return "No frames in that range (clips run from about -45 s to +2 s).", True
        out: list[dict] = [{"type": "text", "text": f"{len(got)} {a['crop']} frames from {key}"
                            + (" (hindsight)" if key != "me_team" else "") + ":"}]
        for f in got:
            out.append({"type": "text", "text": f"t = {f.t_rel:+.1f}s (game {datasheet.mmss(f.game_s)})"})
            out.append(_img(f.path))
        return out, False

    def _name(self, pid) -> str:
        p = self.parts.get(pid)
        if not p:
            return "minion/turret/monster"
        return f"{datasheet.display_name(p['championName'])} ({self._side(p['championName'])})"

    def t_timeline(self, a):
        t0 = self.death["time_s"]
        lo, hi = sorted((a["from_s"], a["to_s"]))
        lines = []
        for fr in self.timeline["info"]["frames"]:
            for e in fr["events"]:
                rel = e["timestamp"] / 1000 - t0
                if not lo <= rel <= hi:
                    continue
                k = e["type"]
                if k == "CHAMPION_KILL":
                    who = ", ".join(self._name(x) for x in e.get("assistingParticipantIds", []))
                    s = f"{self._name(e.get('killerId'))} killed {self._name(e['victimId'])}" + (f" with {who}" if who else "")
                elif k == "ELITE_MONSTER_KILL":
                    s = f"{self._name(e.get('killerId'))} took {e.get('monsterSubType') or e.get('monsterType')}"
                elif k == "BUILDING_KILL":
                    s = f"{e.get('laneType', '')} {e.get('towerType') or e.get('buildingType')} destroyed (team {e.get('teamId')} lost it)"
                elif k == "WARD_PLACED":
                    s = f"{self._name(e.get('creatorId'))} placed a {e.get('wardType', 'ward').lower()}"
                elif k == "ITEM_PURCHASED":
                    s = f"{self._name(e.get('participantId'))} bought item {e.get('itemId')}"
                elif k == "LEVEL_UP":
                    s = f"{self._name(e.get('participantId'))} reached level {e.get('level')}"
                else:
                    continue
                pos = e.get("position")
                lines.append(f"{rel:+.0f}s ({datasheet.mmss(e['timestamp'] / 1000)}): {s}"
                             + (f" at {datasheet.zone(pos['x'], pos['y'])}" if pos else ""))
        return "\n".join(lines) or "No events in that range."

    def t_player_state(self, a):
        p = next((p for p in self.parts.values() if p["championName"].lower() == a["champion"].lower()
                  or datasheet.display_name(p["championName"]).lower() == a["champion"].lower()), None)
        if not p:
            return f"No champion {a['champion']!r} in this game.", True
        want = (self.death["time_s"] + a["at_s"]) * 1000
        fr = min(self.timeline["info"]["frames"], key=lambda f: abs(f["timestamp"] - want))
        pf = fr["participantFrames"][str(p["participantId"])]
        pos = pf.get("position", {})
        return (f"{datasheet.display_name(p['championName'])} ({self._side(p['championName'])}) at "
                f"{datasheet.mmss(fr['timestamp'] / 1000)} ({(fr['timestamp'] / 1000 - self.death['time_s']):+.0f}s): "
                f"level {pf.get('level')}, {pf.get('totalGold')} total gold ({pf.get('currentGold')} unspent), "
                f"{pf.get('minionsKilled', 0)} lane CS + {pf.get('jungleMinionsKilled', 0)} jungle CS, "
                f"near {datasheet.zone(pos.get('x', 0), pos.get('y', 0)) if pos else 'unknown'}. "
                "Snapshots are once a minute, so the position can be up to 30 s off.")

    def t_request_pov(self, a):
        champ = next((p["championName"] for p in self.parts.values() if p["championName"].lower() == a["champion"].lower()
                      or datasheet.display_name(p["championName"]).lower() == a["champion"].lower()), None)
        if not champ:
            return f"No champion {a['champion']!r} in this game.", True
        if champ in self.views():
            return f"{champ}'s view is already recorded: use get_frames with view {champ!r}."
        povs.add(self.dir, self.death["index"], champ, a["reason"], by="investigator")
        return (f"Queued {champ}'s view. It is not available in this run; this death will be reviewed again once "
                "it is recorded. Carry on with what you have.")

    def t_past_deaths(self, a):
        out = []
        for rp in sorted(self.s.clips_dir.glob("*/death_*_review.json")):
            if rp.parent == self.dir and rp.name.startswith(self.tag):
                continue
            r = json.loads(rp.read_text())
            if a["cause"] in (r.get("primary_cause"), *r.get("causes", [])):
                from .review import lesson_text
                out.append(f"{rp.parent.name} {rp.name[:8]}: {r['verdict']}. {r['headline']} Lesson: {lesson_text(r['lesson'])}")
        return "\n".join(out[:8]) or "No earlier deaths with that cause."

    def _submit_tool(self) -> dict:
        schema = copy.deepcopy(self.review_agent.schema)
        schema["properties"]["verdict_evidence"] = {
            "type": "array",
            "description": "The facts the verdict rests on, each with where it came from.",
            "items": {"type": "object", "properties": {
                "fact": {"type": "string"},
                "source": {"type": "string", "enum": FAIR + HINDSIGHT}},
                "required": ["fact", "source"], "additionalProperties": False}}
        schema["required"] = schema["required"] + ["verdict_evidence"]
        return {"name": "submit_review", "input_schema": schema,
                "description": "Submit the final review of this death. Call it once, when you are done investigating."}

    def check_submission(self, r: dict) -> str | None:
        ev = r.get("verdict_evidence") or []
        if not any(e["source"] in FAIR for e in ev):
            return ("Rejected: the verdict must rest on at least one fact your student could see "
                    f"({', '.join(FAIR)}). Facts from {', '.join(HINDSIGHT)} go in 'hindsight'. Fix and submit again.")
        return None

    # ---------- the loop ----------
    def opening(self) -> list[dict]:
        st = self.cfg["start"]
        team_clip = _clip(self.death, "team", self.dir)
        start, t = self.death["clip_start_s"], self.death["time_s"]
        sheet = rank_line(self.rank) + datasheet.build(self.match, self.timeline, self.me["participantId"], t, self.s.clips_dir / "_cache")
        triage = json.loads((self.dir / f"{self.tag}_triage.json").read_text())
        triage.pop("usage", None)
        c: list[dict] = [{"type": "text", "text": "DATA SHEET\n" + sheet},
                         {"type": "text", "text": "FIRST REVIEW (a draft to check)\n" + json.dumps(triage, indent=1)},
                         {"type": "text", "text": "RECORDED VIEWS\n" + self.t_list_views({})}]
        for kind, key, label in (("full", "team_full", "TEAM VISION"), ("minimap", "team_minimap", "MINIMAP"),
                                 ("hud", "team_hud", "YOUR PANEL")):
            for f in frames.extract(team_clip, start, t, st[key], self.work / "start", kind=kind):
                c.append({"type": "text", "text": f"[{label}] t = {f.t_rel:+.1f}s (game {datasheet.mmss(f.game_s)})"})
                c.append(_img(f.path))
        c.append({"type": "text", "text": "Investigate this death with the tools, then call submit_review."})
        return c

    def run(self) -> dict:
        import anthropic
        client = anthropic.Anthropic()
        b = self.cfg["budget"]
        messages = [{"role": "user", "content": self.opening()}]
        usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
        rejected = 0
        for turn in range(int(b["max_turns"])):
            _mark_cache(messages)
            with client.beta.messages.stream(
                model=self.model, max_tokens=int(self.cfg["model"]["max_tokens"]),
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                thinking={"type": "adaptive"}, output_config={"effort": self.effort},
                system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                tools=self.tools, tool_choice={"type": "auto"}, messages=messages,
            ) as stream:
                msg = stream.get_final_message()
            for k in usage:
                usage[k] += getattr(msg.usage, k, 0) or 0
            if msg.stop_reason == "refusal":
                raise RuntimeError("Claude declined to review this death")
            if msg.stop_reason == "max_tokens":
                raise RuntimeError("The investigation ran out of output tokens")
            messages.append({"role": "assistant", "content": msg.content})
            uses = [blk for blk in msg.content if blk.type == "tool_use"]
            if not uses:
                messages.append({"role": "user", "content": "Call submit_review with your final review now."})
                continue
            results = []
            for u in uses:
                if u.name == "submit_review":
                    problem = self.check_submission(u.input)
                    self.log.append({"tool": "submit_review", "accepted": not problem})
                    if not problem:
                        return {**u.input, "_usage": {**usage, "model": msg.model}}
                    rejected += 1
                    if rejected > 2:
                        raise RuntimeError("The verdict kept resting on hindsight only")
                    results.append({"type": "tool_result", "tool_use_id": u.id, "content": problem, "is_error": True})
                    continue
                self.calls += 1
                if self.calls > int(b["max_tool_calls"]):
                    results.append({"type": "tool_result", "tool_use_id": u.id, "is_error": True,
                                    "content": "Tool budget used up. Call submit_review now with what you have."})
                    continue
                out, err = self.dispatch(u.name, u.input)
                self.log.append({"tool": u.name, "input": u.input, "error": err,
                                 "summary": out if isinstance(out, str) else out[0]["text"]})
                results.append({"type": "tool_result", "tool_use_id": u.id, "content": out, "is_error": err})
                print(f"    {u.name}({json.dumps(u.input)[:100]}){' ERROR' if err else ''}")
            left = int(b["max_tool_calls"]) - self.calls
            if left <= 2:
                results.append({"type": "text", "text": f"{max(0, left)} tool calls left."})
            messages.append({"role": "user", "content": results})
        raise RuntimeError("The investigation did not finish within the turn limit")

    def dispatch(self, name: str, a: dict):
        fn = getattr(self, "t_" + name, None)
        if not fn:
            return f"Unknown tool {name}", True
        try:
            out = fn(a)
        except Exception as e:  # report tool failures to the agent instead of crashing the run
            return f"{name} failed: {e}", True
        return out if isinstance(out, tuple) else (out, False)


def _mark_cache(messages: list[dict]) -> None:
    """Keep one cache breakpoint, on the newest user message, so each turn re-reads the rest cheaply."""
    for m in messages:
        if m["role"] == "user" and isinstance(m["content"], list):
            for blk in m["content"]:
                if isinstance(blk, dict):
                    blk.pop("cache_control", None)
    last = messages[-1]
    if last["role"] == "user" and isinstance(last["content"], list) and last["content"]:
        last["content"][-1]["cache_control"] = {"type": "ephemeral"}


def investigate_death(s: config.Settings, match_dir: Path, index: int) -> dict:
    tag = f"death_{index:02d}"
    review_p, triage_p = match_dir / f"{tag}_review.json", match_dir / f"{tag}_triage.json"
    if not triage_p.exists():
        r = json.loads(review_p.read_text())
        if r.get("mode") == "investigated":
            raise SystemExit(f"{tag} is investigated but its triage review is missing")
        shutil.copy(review_p, triage_p)
    inv = Investigation(s, match_dir, index)
    print(f"{tag}: investigating with {inv.model}, views: {', '.join(inv.views())}")
    r = inv.run()
    u = r.pop("_usage")
    usage = {**u, "agent": "investigator", "role": inv.review_agent.role, "rank": inv.rank,
             "level": inv.review_agent.level,
             "prompt_version": inv.review_agent.version, "tool_calls": inv.calls}
    from datetime import datetime
    out = {**r, "mode": "investigated", "investigated_at": datetime.now().isoformat(timespec="seconds"),
           "investigation": inv.log, "views_used": sorted(inv.views()), "usage": usage}
    review_p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    (match_dir / f"{tag}_review.md").write_text(to_markdown(r, inv.death, inv.me, inv.info["match_id"], usage), encoding="utf-8")
    cost = (u["input_tokens"] * 4 + u["cache_creation_input_tokens"] * 5 + u["cache_read_input_tokens"] * 0.4
            + u["output_tokens"] * 20) / 1e6
    print(f"  {r['verdict']}: {r['headline']}")
    print(f"  {inv.calls} tool calls, about ${cost:.2f}")
    return out


def investigate_match(s: config.Settings, match_dir: Path, only: int | None = None) -> int:
    """Investigate every flagged death whose extra views are recorded (or that has none pending)."""
    info = json.loads((match_dir / "deaths.json").read_text())
    pending = {r["death"] for r in povs.pending(match_dir)}
    asked = {r["death"] for r in povs.load(match_dir)}
    n = 0
    for d in info["deaths"]:
        i = d["index"]
        if only and i != only:
            continue
        rp = match_dir / f"death_{i:02d}_review.json"
        if not rp.exists() or (not only and (i not in asked or i in pending)):
            continue
        r = json.loads(rp.read_text())
        latest = max((x["added"] for x in povs.load(match_dir) if x["death"] == i), default="")
        if not only and r.get("mode") == "investigated" and r.get("investigated_at", "") >= latest:
            continue
        investigate_death(s, match_dir, i)
        n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--match", required=True)
    ap.add_argument("--death", type=int)
    args = ap.parse_args()
    s = config.load()
    md = s.clips_dir / args.match
    if args.death:
        investigate_death(s, md, args.death)
    else:
        print(f"Investigated {investigate_match(s, md)} death(s).")


if __name__ == "__main__":
    main()
