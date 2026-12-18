"""League Client (LCU) local API: replay download and launch.

The LCU is unsupported by Riot and may change without notice, so every call here is defensive.
"""
from __future__ import annotations

import base64
import time
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

CONTEXT = {"componentType": "replay-button_match-history"}


class ReplayUnavailable(RuntimeError):
    """The client can't play this replay (old patch, expired, ...). Retrying won't help."""


class LCU:
    def __init__(self, league_dir: Path):
        lockfile = league_dir / "lockfile"
        if not lockfile.exists():
            raise RuntimeError(f"League client is not running (no {lockfile}). Open the League client and sign in.")
        _name, _pid, port, password, proto = lockfile.read_text().strip().split(":")
        self.base = f"{proto}://127.0.0.1:{port}"
        self.session = requests.Session()
        self.session.verify = False
        token = base64.b64encode(f"riot:{password}".encode()).decode()
        self.session.headers["Authorization"] = f"Basic {token}"

    def get(self, path: str):
        r = self.session.get(self.base + path, timeout=15)
        r.raise_for_status()
        return r.json() if r.content else None

    def post(self, path: str, body=None):
        r = self.session.post(self.base + path, json=body, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"LCU POST {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else None

    # ---- replays ----
    def replay_state(self, game_id: int) -> dict:
        r = self.session.get(self.base + f"/lol-replays/v1/metadata/{game_id}", timeout=15)
        if r.status_code == 404:
            return {}
        r.raise_for_status()
        return r.json()

    def register_game(self, game_id: int, game_version: str, queue_id: int, game_end_ms: int,
                      game_type: str = "MATCHED_GAME") -> None:
        """Tell the client about a game so it starts tracking its replay (what opening match history does)."""
        self.post(f"/lol-replays/v2/metadata/{game_id}/create", {
            "gameVersion": game_version, "gameType": game_type,
            "queueId": queue_id, "gameEnd": game_end_ms,
        })

    def replays_folder(self) -> str:
        return self.get("/lol-replays/v1/rofls/path")

    def ensure_downloaded(self, game_id: int, timeout_s: int = 300) -> None:
        deadline = time.time() + timeout_s
        requested = False
        while time.time() < deadline:
            state = (self.replay_state(game_id) or {}).get("state", "")
            if state == "watch":
                return
            if state in ("incompatible", "missingOrExpired", "unsupported", "error", "lost"):
                raise ReplayUnavailable(f"Replay for game {game_id} can't be used: state={state}. "
                                   "Replays only play on the patch they were recorded on.")
            if state == "download" and not requested:
                print(f"  downloading replay {game_id} ...")
                self.post(f"/lol-replays/v1/rofls/{game_id}/download", CONTEXT)
                requested = True
            time.sleep(2)
        raise TimeoutError(f"Replay {game_id} did not finish downloading in {timeout_s}s")

    def watch(self, game_id: int) -> None:
        self.post(f"/lol-replays/v1/rofls/{game_id}/watch", CONTEXT)

    # ---- fallback match data (no Riot API key needed) ----
    def current_puuid(self) -> str:
        return self.get("/lol-summoner/v1/current-summoner")["puuid"]

    def recent_game_ids(self, count: int = 10) -> list[int]:
        data = self.get(f"/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex={count}")
        return [g["gameId"] for g in data["games"]["games"]]
