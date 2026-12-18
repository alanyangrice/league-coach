import sys, time, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaguecoach import config
from leaguecoach.lcu import LCU
from leaguecoach.replay_api import ReplayAPI
s = config.load(); rp = ReplayAPI()
try: rp.playback()
except Exception:
    LCU(s.league_dir).watch(5699767997); rp.wait_until_ready(); time.sleep(3)
out = s.clips_dir / "followprobe"; out.mkdir(parents=True, exist_ok=True)
interval = float(sys.argv[1])
rp.seek(410, paused=True)
rp.post("/replay/render", {"cameraMode": "top", "selectionName": "ACY", "cameraAttached": True})
rp.post("/replay/recording", {"recording": True, "codec": "webm", "startTime": 410, "endTime": 420,
    "framesPerSecond": 30, "enforceFrameRate": False, "path": str(out)})
rp.play(); time.sleep(0.5)
n = 0; states = set()
while rp.get("/replay/recording")["recording"]:
    r = rp.render(); states.add((r.get("selectionName"), r.get("cameraAttached")))
    rp.post("/replay/render", {"selectionName": "ACY", "cameraAttached": True}); n += 1
    time.sleep(interval)
print("reasserts", n, "states seen", states, rp.get("/replay/recording")["path"])
rp.pause()
