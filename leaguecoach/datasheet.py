"""Build a plain-text game-data sheet for one death from Match-V5 match + timeline JSON.

Everything here comes from Riot's official match data. It is what the replay frames can't show
reliably: exact levels, gold, items, the damage that killed you, and what happened on the map
in the minutes before.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import requests

DDRAGON = "https://ddragon.leagueoflegends.com"


def _ddragon(cache_dir: Path, game_version: str) -> tuple[dict, dict]:
    """Item and summoner-spell names for the game's patch (cached on disk)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    major_minor = ".".join(game_version.split(".")[:2])
    cache = cache_dir / f"ddragon_{major_minor}.json"
    if cache.exists():
        d = json.loads(cache.read_text())
        return d["items"], d["spells"]
    versions = requests.get(f"{DDRAGON}/api/versions.json", timeout=15).json()
    ver = next((v for v in versions if v.startswith(major_minor + ".")), versions[0])
    items = requests.get(f"{DDRAGON}/cdn/{ver}/data/en_US/item.json", timeout=15).json()["data"]
    spells = requests.get(f"{DDRAGON}/cdn/{ver}/data/en_US/summoner.json", timeout=15).json()["data"]
    d = {
        "items": {k: v["name"] for k, v in items.items()},
        "spells": {v["key"]: v["name"] for v in spells.values()},
    }
    cache.write_text(json.dumps(d))
    return d["items"], d["spells"]


def zone(x: float, y: float) -> str:
    """Rough Summoner's Rift area for a map coordinate (blue base bottom-left, red base top-right)."""
    if x < 2600 and y < 2600:
        return "blue base"
    if x > 12200 and y > 12200:
        return "red base"
    if x < 2200 or y > 12600:
        return "top lane"
    if y < 2200 or x > 12600:
        return "bot lane"
    side = (y - x) / math.sqrt(2)          # >0 above the mid diagonal (top side)
    half = (x + y - 14800) / math.sqrt(2)  # <0 blue half, >0 red half
    if abs(side) < 800:
        return "mid lane"
    if abs(half) < 900:
        return "river, " + ("top side" if side > 0 else "bot side")
    return ("blue" if half < 0 else "red") + "-side jungle, " + ("top half" if side > 0 else "bottom half")


def mmss(t: float) -> str:
    t = max(0, int(round(t)))
    return f"{t // 60:02d}:{t % 60:02d}"


def build(match: dict, timeline: dict, my_pid: int, death_time_s: float, cache_dir: Path) -> str:
    info = match["info"]
    parts = {p["participantId"]: p for p in info["participants"]}
    me = parts[my_pid]
    my_team = me["teamId"]
    item_names, spell_names = _ddragon(cache_dir, info["gameVersion"])
    t_ms = death_time_s * 1000

    def name(pid: int) -> str:
        p = parts.get(pid)
        if not p:
            return "minion/turret/monster"
        tag = "ally" if p["teamId"] == my_team else "enemy"
        if pid == my_pid:
            tag = "YOU"
        pos = p.get("teamPosition") or p.get("individualPosition") or "?"
        return f"{display_name(p['championName'])} ({tag}, {pos.lower()})"

    events = [e for f in timeline["info"]["frames"] for e in f.get("events", [])]
    before = [e for e in events if e["timestamp"] <= t_ms]

    # Levels, inventories, wards, up to the moment of death.
    level = defaultdict(lambda: 1)
    inv: dict[int, list[int]] = defaultdict(list)
    wards_placed = defaultdict(int)
    wards_recent = defaultdict(int)
    for e in before:
        typ, pid = e["type"], e.get("participantId")
        if typ == "LEVEL_UP":
            level[pid] = e["level"]
        elif typ == "ITEM_PURCHASED":
            inv[pid].append(e["itemId"])
        elif typ in ("ITEM_SOLD", "ITEM_DESTROYED"):
            if e["itemId"] in inv[pid]:
                inv[pid].remove(e["itemId"])
        elif typ == "ITEM_UNDO":
            if e.get("beforeId") and e["beforeId"] in inv[pid]:
                inv[pid].remove(e["beforeId"])
            if e.get("afterId"):
                inv[pid].append(e["afterId"])
        elif typ == "WARD_PLACED" and e.get("wardType") not in ("UNDEFINED", None):
            wards_placed[e["creatorId"]] += 1
            if e["timestamp"] >= t_ms - 180_000:
                wards_recent[e["creatorId"]] += 1

    # Gold and positions from the last per-minute frame before the death.
    frames = timeline["info"]["frames"]
    prev = max((f for f in frames if f["timestamp"] <= t_ms), key=lambda f: f["timestamp"])
    pf = prev["participantFrames"]
    frame_age = death_time_s - prev["timestamp"] / 1000

    kill_ev = next(
        (e for e in before[::-1] if e["type"] == "CHAMPION_KILL" and e.get("victimId") == my_pid
         and abs(e["timestamp"] - t_ms) < 1500),
        None,
    )

    L: list[str] = []
    L.append(f"GAME: {info.get('gameMode')} queue {info.get('queueId')}, patch {info['gameVersion']}, "
             f"length {mmss(info['gameDuration'])}. You were {display_name(me['championName'])} "
             f"({(me.get('teamPosition') or '?').lower()}) on the {'blue' if my_team == 100 else 'red'} team. "
             f"Your team {'won' if me['win'] else 'lost'}.")
    L.append(f"THIS DEATH: at {mmss(death_time_s)} game time, at map position "
             f"({kill_ev['position']['x']}, {kill_ev['position']['y']}) = {zone(**kill_ev['position'])}."
             if kill_ev else f"THIS DEATH: at {mmss(death_time_s)} game time.")
    if kill_ev:
        L.append(f"Killed by {name(kill_ev.get('killerId', 0))}; assists: "
                 f"{', '.join(name(a) for a in kill_ev.get('assistingParticipantIds', [])) or 'none'}. "
                 f"Bounty {kill_ev.get('bounty', 0)}g, shutdown {kill_ev.get('shutdownBounty', 0)}g.")

        # Damage you took, grouped by source.
        by_src: dict[str, dict] = {}
        for d in kill_ev.get("victimDamageReceived", []):
            src = d.get("name") or "?"
            if d.get("participantId") in parts:
                src = name(d["participantId"])
            s = by_src.setdefault(src, {"physical": 0, "magic": 0, "true": 0, "spells": set()})
            s["physical"] += d.get("physicalDamage", 0)
            s["magic"] += d.get("magicDamage", 0)
            s["true"] += d.get("trueDamage", 0)
            if d.get("spellName"):
                s["spells"].add(d["spellName"])
        total = sum(s["physical"] + s["magic"] + s["true"] for s in by_src.values()) or 1
        L.append("\nDAMAGE YOU TOOK in the last seconds (Riot's death recap):")
        for src, s in sorted(by_src.items(), key=lambda kv: -(kv[1]["physical"] + kv[1]["magic"] + kv[1]["true"])):
            tot = s["physical"] + s["magic"] + s["true"]
            L.append(f"  {src}: {tot} ({100 * tot // total}%) = {s['physical']} physical, {s['magic']} magic, "
                     f"{s['true']} true; abilities: {', '.join(sorted(s['spells'])) or '-'}")

        dealt = sum(d.get("physicalDamage", 0) + d.get("magicDamage", 0) + d.get("trueDamage", 0)
                    for d in kill_ev.get("victimDamageDealt", []))
        L.append(f"Damage you dealt to champions in the same window: {dealt}.")

    # Everyone's state.
    L.append(f"\nPLAYERS (level and items at the moment of death; gold and positions from the "
             f"{mmss(prev['timestamp'] / 1000)} snapshot, {frame_age:.0f}s before the death):")
    team_gold = defaultdict(int)
    for team in (my_team, 300 - my_team):
        L.append("  " + ("Your team:" if team == my_team else "Enemy team:"))
        for pid, p in sorted(parts.items()):
            if p["teamId"] != team:
                continue
            fr = pf[str(pid)]
            team_gold[team] += fr["totalGold"]
            items = [item_names.get(str(i), str(i)) for i in inv[pid]]
            spells = "/".join(spell_names.get(str(p.get(k)), "?") for k in ("summoner1Id", "summoner2Id"))
            pos = fr.get("position", {"x": 0, "y": 0})
            L.append(f"    {name(pid)} lvl {level[pid]}, {fr['totalGold']}g earned ({fr['currentGold']}g unspent), "
                     f"spells {spells}; at {zone(pos['x'], pos['y'])} ({pos['x']},{pos['y']}); "
                     f"items: {', '.join(items) or 'none'}; wards placed {wards_placed[pid]} "
                     f"({wards_recent[pid]} in last 3 min)")
    gd = team_gold[my_team] - team_gold[300 - my_team]
    L.append(f"  Team gold difference: {'+' if gd >= 0 else ''}{gd}g for your team.")

    # What happened on the map recently.
    L.append("\nMAP EVENTS in the 3 minutes before the death (and 30 s after):")
    for e in events:
        if not (t_ms - 180_000 <= e["timestamp"] <= t_ms + 30_000):
            continue
        when = e["timestamp"] / 1000 - death_time_s
        tag = f"  {mmss(e['timestamp'] / 1000)} ({when:+.0f}s)"
        typ = e["type"]
        if typ == "CHAMPION_KILL":
            pos = e.get("position", {})
            L.append(f"{tag} {name(e.get('killerId', 0))} killed {name(e['victimId'])} at "
                     f"{zone(pos.get('x', 0), pos.get('y', 0))}"
                     + (f", assists {', '.join(name(a) for a in e.get('assistingParticipantIds', []))}"
                        if e.get("assistingParticipantIds") else ""))
        elif typ == "ELITE_MONSTER_KILL":
            team = "your team" if e.get("killerTeamId") == my_team else "enemy team"
            L.append(f"{tag} {team} took {e.get('monsterSubType') or e.get('monsterType')}")
        elif typ == "BUILDING_KILL":
            owner = "your" if e.get("teamId") == my_team else "enemy"
            L.append(f"{tag} {owner} {e.get('laneType', '').lower().replace('_', ' ')} "
                     f"{(e.get('towerType') or e.get('buildingType', '')).lower().replace('_', ' ')} destroyed")
        elif typ == "TURRET_PLATE_DESTROYED":
            owner = "your" if e.get("teamId") == my_team else "enemy"
            L.append(f"{tag} {owner} {e.get('laneType', '').lower().replace('_', ' ')} turret plate taken")
    L.append("\nMap coordinates run 0 to ~14800; blue base is bottom-left (0,0), red base top-right.")
    return "\n".join(L)


_DISPLAY = {"MonkeyKing": "Wukong", "Kaisa": "Kai'Sa", "KSante": "K'Sante", "Belveth": "Bel'Veth",
            "Chogath": "Cho'Gath", "Khazix": "Kha'Zix", "Velkoz": "Vel'Koz", "KogMaw": "Kog'Maw",
            "RekSai": "Rek'Sai", "FiddleSticks": "Fiddlesticks", "Nunu": "Nunu & Willump"}


def display_name(champ: str) -> str:
    return _DISPLAY.get(champ, champ)
