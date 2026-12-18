"""Debug probe: open a replay, then log what the recorder and camera do second by second.

    python tools/probe_recording.py <gameId> <start_s> <end_s>
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaguecoach import config  # noqa: E402
from leaguecoach.lcu import LCU  # noqa: E402
from leaguecoach.replay_api import ReplayAPI  # noqa: E402

game_id, start, end = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
s = config.load()
rp = ReplayAPI()
try:
    rp.playback()
except Exception:
    LCU(s.league_dir).watch(game_id)
    rp.wait_until_ready()
    time.sleep(3)

def cam():
    r = rp.render()
    return {k: r.get(k) for k in ("selectionName", "cameraAttached", "cameraMode", "fogOfWar")}

print("players:", [(p.get("riotIdGameName"), p.get("championName"), p.get("team")) for p in rp.live_players() or []])
print("initial:", cam())
rp.seek(start, paused=True)
print("after seek:", cam())
rp.post("/replay/render", {"selectionName": "ACY", "cameraAttached": True})
time.sleep(0.5)
print("after lock:", cam())
out = s.clips_dir / "probe"
out.mkdir(parents=True, exist_ok=True)
rp.post("/replay/recording", {"recording": True, "codec": "webm", "startTime": start, "endTime": end,
                              "framesPerSecond": 30, "enforceFrameRate": True, "lossless": False,
                              "path": str(out)})
rp.play()
t0 = time.time()
while time.time() - t0 < (end - start) * 3 + 30:
    rec = rp.get("/replay/recording")
    pb = rp.playback()
    print(f"{time.time()-t0:5.1f}s rec={rec.get('recording')} cur={rec.get('currentTime'):.1f} "
          f"game={pb['time']:.1f} paused={pb['paused']} speed={pb['speed']} cam={cam()['cameraAttached']}")
    if not rec.get("recording") and time.time() - t0 > 5:
        break
    time.sleep(1)
print(json.dumps(rp.get("/replay/recording")))
rp.pause()
