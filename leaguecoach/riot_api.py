"""Riot Games API (Account-V1, Match-V5, League-V4) client and death extraction."""
from __future__ import annotations

import time
from dataclasses import dataclass, asdict
from urllib.parse import quote

import requests


class RiotAPI:
    def __init__(self, api_key: str, region: str):
        if not api_key:
            raise RuntimeError("RIOT_API_KEY is not set. Put it in league-coach/.env (see .env.example).")
        self.base = f"https://{region}.api.riotgames.com"
        self.session = requests.Session()
        self.session.headers["X-Riot-Token"] = api_key

    def _get(self, path: str, params: dict | None = None):
        for _ in range(5):
            r = self.session.get(self.base + path, params=params, timeout=20)
            if r.status_code == 429:
                time.sleep(int(r.headers.get("Retry-After", "5")))
                continue
            if r.status_code in (401, 403):
                raise RuntimeError(f"Riot API refused the key ({r.status_code}). Personal/dev keys expire; check it.")
            r.raise_for_status()
            return r.json()
        raise RuntimeError("Riot API rate limit: gave up after retries")

    def puuid(self, riot_id: str) -> str:
        name, _, tag = riot_id.partition("#")
        if not tag:
            raise ValueError("RIOT_ID must look like GameName#TAG")
        data = self._get(f"/riot/account/v1/accounts/by-riot-id/{quote(name)}/{quote(tag)}")
        return data["puuid"]

    def match_ids(self, puuid: str, count: int = 10) -> list[str]:
        return self._get(f"/lol/match/v5/matches/by-puuid/{puuid}/ids", {"start": 0, "count": count})

    def match(self, match_id: str) -> dict:
        return self._get(f"/lol/match/v5/matches/{match_id}")

    def timeline(self, match_id: str) -> dict:
        return self._get(f"/lol/match/v5/matches/{match_id}/timeline")

    def solo_rank(self, puuid: str, platform: str) -> str:
        """Solo queue rank such as "GOLD IV", or "UNRANKED". League-V4 lives on the platform host (e.g. na1)."""
        r = self.session.get(f"https://{platform.lower()}.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}",
                             timeout=20)
        r.raise_for_status()
        solo = next((e for e in r.json() if e.get("queueType") == "RANKED_SOLO_5x5"), None)
        if not solo:
            return "UNRANKED"
        tier = solo["tier"]
        return tier if tier in ("MASTER", "GRANDMASTER", "CHALLENGER") else f"{tier} {solo['rank']}"


@dataclass
class Death:
    index: int
    time_s: float               # game time of the death, seconds
    killer: str                 # champion name, or "Minion/Turret/..." when no champion
    assisters: list[str]
    position: dict              # {"x":..,"y":..}
    damage_received: list[dict] # victimDamageReceived, trimmed

    def to_dict(self) -> dict:
        return asdict(self)


def find_deaths(match: dict, timeline: dict, puuid: str) -> tuple[dict, list[Death]]:
    """Return (my participant summary, my deaths in order)."""
    parts = match["info"]["participants"]
    me = next(p for p in parts if p["puuid"] == puuid)
    champ_by_pid = {p["participantId"]: p["championName"] for p in parts}
    my_pid = me["participantId"]

    deaths: list[Death] = []
    for frame in timeline["info"]["frames"]:
        for ev in frame.get("events", []):
            if ev.get("type") != "CHAMPION_KILL" or ev.get("victimId") != my_pid:
                continue
            killer_id = ev.get("killerId", 0)
            dmg = [
                {
                    "source": d.get("name"),
                    "spell": d.get("spellName"),
                    "slot": d.get("spellSlot"),
                    "physical": d.get("physicalDamage", 0),
                    "magic": d.get("magicDamage", 0),
                    "true": d.get("trueDamage", 0),
                }
                for d in ev.get("victimDamageReceived", [])
            ]
            deaths.append(Death(
                index=len(deaths) + 1,
                time_s=ev["timestamp"] / 1000.0,
                killer=champ_by_pid.get(killer_id, "non-champion"),
                assisters=[champ_by_pid.get(a, str(a)) for a in ev.get("assistingParticipantIds", [])],
                position=ev.get("position", {}),
                damage_received=dmg,
            ))
    summary = {
        "championName": me["championName"],
        "teamId": me["teamId"],          # 100 = blue (ORDER), 200 = red (CHAOS)
        "participantId": my_pid,
        "summonerName": me.get("riotIdGameName") or me.get("summonerName"),
    }
    return summary, deaths


def game_id_of(match_id: str) -> int:
    """'NA1_5123456789' -> 5123456789 (the id the League client uses for replays)."""
    return int(match_id.split("_", 1)[1])
