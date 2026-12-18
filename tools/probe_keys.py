"""python tools/probe_keys.py <label> <keys before recording, comma separated> [key to re-press while recording]"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaguecoach import config, keys
from leaguecoach.lcu import LCU
from leaguecoach.replay_api import ReplayAPI
s = config.load(); rp = ReplayAPI()
try: rp.playback()
except Exception:
    LCU(s.league_dir).watch(5699767997); rp.wait_until_ready(); time.sleep(3)
out = s.clips_dir / f"keyprobe_{sys.argv[1]}"; out.mkdir(parents=True, exist_ok=True)
rp.seek(410, paused=True)
keys.focus_league()
for k in [x for x in sys.argv[2].split(",") if x]:
    if k == "top": rp.post("/replay/render", {"cameraMode": "top", "cameraAttached": False})
    else: keys.press(*k.split("+"))
    time.sleep(0.3)
rp.post("/replay/recording", {"recording": True, "codec": "webm", "startTime": 410, "endTime": 414,
    "framesPerSecond": 30, "enforceFrameRate": False, "path": str(out)})
rp.play(); spam = sys.argv[3] if len(sys.argv) > 3 else ""
time.sleep(0.3)
while rp.get("/replay/recording")["recording"]:
    if spam: keys.press(spam, hold=0.02)
    time.sleep(0.15)
rp.pause()
