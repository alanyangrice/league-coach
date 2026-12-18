"""The game's local Replay API (https://127.0.0.1:2999), available while a replay is open.

Needs EnableReplayApi=1 under [General] in League's Config/game.cfg.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE = "https://127.0.0.1:2999"


class ReplayAPI:
    def __init__(self):
        self.s = requests.Session()
        self.s.verify = False

    def get(self, path: str):
        r = self.s.get(BASE + path, timeout=10)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, body: dict):
        r = self.s.post(BASE + path, json=body, timeout=10)
        r.raise_for_status()
        return r.json() if r.content else None

    # ---- lifecycle ----
    def wait_until_ready(self, timeout_s: int = 240) -> dict:
        """Wait for the replay to load and the clock to start moving."""
        deadline = time.time() + timeout_s
        last = None
        while time.time() < deadline:
            try:
                pb = self.get("/replay/playback")
                if pb.get("length", 0) > 0 and last is not None and pb["time"] != last:
                    return pb
                last = pb.get("time")
            except requests.RequestException:
                pass
            time.sleep(2)
        raise TimeoutError("Replay API never came up. Is EnableReplayApi=1 set in game.cfg?")

    def openapi(self) -> dict | None:
        for path in ("/swagger/v3/openapi.json", "/swagger/v2/swagger.json"):
            try:
                return self.get(path)
            except requests.RequestException:
                continue
        return None

    # ---- controls ----
    def playback(self) -> dict:
        return self.get("/replay/playback")

    def seek(self, t: float, paused: bool = True, speed: float = 1.0) -> None:
        self.post("/replay/playback", {"time": max(0.0, t), "paused": paused, "speed": speed})
        # seeking is async; wait for it to settle
        for _ in range(60):
            pb = self.playback()
            if not pb.get("seeking") and abs(pb["time"] - max(0.0, t)) < 2.0:
                return
            time.sleep(0.25)

    def play(self) -> None:
        self.post("/replay/playback", {"paused": False})

    def pause(self) -> None:
        self.post("/replay/playback", {"paused": True})

    def render(self) -> dict:
        return self.get("/replay/render")

    def lock_camera_on(self, names: list[str]) -> str | None:
        """Attach the camera to the first name the game accepts. Returns the accepted name."""
        for name in names:
            if not name:
                continue
            try:
                self.post("/replay/render", {"selectionName": name, "cameraAttached": True})
            except requests.HTTPError:
                continue
            time.sleep(0.3)
            r = self.render()
            if r.get("selectionName") and r.get("cameraAttached"):
                return r["selectionName"]
        return None

    def set_view(self, fog_of_war: bool = True) -> None:
        self.post("/replay/render", {
            "fogOfWar": fog_of_war,
            "interfaceTimeline": False,   # hide the replay scrub bar
            "interfaceReplay": False,
        })

    # ---- recording ----
    def record(self, start: float, end: float, out_dir: Path, fps: int,
               follow_key: str | None = None, fog_key: str | None = None, timeout_pad_s: float = 60) -> Path | None:
        """Record [start, end] game seconds in real time. Output size is the game window size.

        follow_key: the replay hotkey that selects your champion (1-5 blue, q-w-e-r-t red).
        The API's own camera lock is overridden by the directed camera, so instead we switch the
        replay to manual camera (S) and re-press the player key a few times a second, which keeps
        re-centring the camera on that champion.
        """
        from . import keys
        out_dir.mkdir(parents=True, exist_ok=True)
        before = set(out_dir.glob("*.webm"))
        self.seek(start, paused=True)
        if follow_key:
            self.post("/replay/render", {"cameraMode": "top", "cameraAttached": False})
            keys.focus_league()
            keys.press("s")
            keys.press(follow_key)
        if fog_key:  # F1 = blue team vision, F2 = red team vision, F3 = both
            keys.focus_league()
            keys.press(fog_key)
        self.post("/replay/recording", {
            "recording": True,
            "codec": "webm",
            "startTime": start,
            "endTime": end,
            "framesPerSecond": fps,
            # enforceFrameRate=True makes the game render faster than real time, and the encoder
            # can't keep up: the tail of the clip is silently dropped. Real time keeps every second.
            "enforceFrameRate": False,
            "lossless": False,
            "path": str(out_dir),
        })
        self.play()
        deadline = time.time() + (end - start) * 4 + timeout_pad_s
        reported = None
        last_poll = 0.0
        while time.time() < deadline:
            if follow_key:
                keys.press(follow_key, hold=0.02)
                time.sleep(0.13)
            else:
                time.sleep(1)
            if time.time() - last_poll < 1:
                continue
            last_poll = time.time()
            rec = self.get("/replay/recording")
            reported = rec.get("path") or reported
            if not rec.get("recording"):
                break
        else:
            self.post("/replay/recording", {"recording": False})
        self.pause()
        new = sorted(set(out_dir.glob("*.webm")) - before, key=lambda p: p.stat().st_mtime)
        if new:
            return new[-1]
        if reported and Path(reported).exists():
            return Path(reported)
        return None

    # ---- Live Client Data during replay ----
    def live_events(self) -> dict | None:
        try:
            return self.get("/liveclientdata/eventdata")
        except requests.RequestException as e:
            return {"error": str(e)}

    def live_players(self) -> list | None:
        try:
            return self.get("/liveclientdata/playerlist")
        except requests.RequestException:
            return None
