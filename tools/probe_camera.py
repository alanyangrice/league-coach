import sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaguecoach import config
from leaguecoach.lcu import LCU
from leaguecoach.replay_api import ReplayAPI
s = config.load(); rp = ReplayAPI()
try: rp.playback()
except Exception:
    LCU(s.league_dir).watch(5699767997); rp.wait_until_ready(); time.sleep(3)
out = s.clips_dir / "camprobe"; out.mkdir(parents=True, exist_ok=True)
tests = json.loads(sys.argv[1])
for i, body in enumerate(tests):
    rp.seek(410, paused=True)
    rp.post("/replay/render", body); time.sleep(0.5)
    r = rp.render(); print(i, body, "->", {k: r.get(k) for k in ("cameraMode","selectionName","cameraAttached")})
    rp.post("/replay/recording", {"recording": True, "codec": "webm", "startTime": 410, "endTime": 418,
        "framesPerSecond": 30, "enforceFrameRate": False, "path": str(out)})
    rp.play(); time.sleep(1)
    while rp.get("/replay/recording")["recording"]: time.sleep(0.5)
    r = rp.render(); print("   after:", {k: r.get(k) for k in ("cameraMode","selectionName","cameraAttached")}, rp.get("/replay/recording")["path"])
    rp.pause()
