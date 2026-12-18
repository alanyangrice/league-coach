"""Fallback: read match + timeline from the League client when no Riot API key is set.

The client's match history returns the older (v4-style) shapes, so this converts them into the
small subset of Match-V5 fields that riot_api.find_deaths reads.
"""
from __future__ import annotations

import requests

from .lcu import LCU


def _champion_names() -> dict[int, str]:
    versions = requests.get("https://ddragon.leagueoflegends.com/api/versions.json", timeout=15).json()
    data = requests.get(
        f"https://ddragon.leagueoflegends.com/cdn/{versions[0]}/data/en_US/champion.json", timeout=15
    ).json()["data"]
    return {int(c["key"]): c["id"] for c in data.values()}


def match_and_timeline(lcu: LCU, game_id: int) -> tuple[dict, dict]:
    game = lcu.get(f"/lol-match-history/v1/games/{game_id}")
    tl = lcu.get(f"/lol-match-history/v1/game-timelines/{game_id}")
    champs = _champion_names()
    ident = {pi["participantId"]: pi.get("player", {}) for pi in game["participantIdentities"]}
    participants = []
    for p in game["participants"]:
        player = ident.get(p["participantId"], {})
        participants.append({
            "participantId": p["participantId"],
            "puuid": player.get("puuid"),
            "teamId": p["teamId"],
            "championName": champs.get(p["championId"], str(p["championId"])),
            "riotIdGameName": player.get("gameName") or player.get("summonerName"),
        })
    match = {"info": {"participants": participants, "gameVersion": game.get("gameVersion")}}
    timeline = {"info": {"frames": tl.get("frames", [])}}
    return match, timeline
