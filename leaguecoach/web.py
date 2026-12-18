"""Phase 3 review page: watch each death's clips beside Claude's review, and keep your own notes.

    python -m leaguecoach.web            # then open http://127.0.0.1:8765

Local only (binds to 127.0.0.1). Notes and tags are saved in clips/<match>/notes.json.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import re
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import config
from .datasheet import display_name

# The review page, built from web/ (React) with `npm run build`. The build is committed, so using
# the coach needs no Node.js.
WEBUI = Path(__file__).parent / "webui"
SAFE = re.compile(r"^[A-Za-z0-9_\-\.]+$")


def _read(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def match_summary(d: Path, queue: dict) -> dict | None:
    info = _read(d / "deaths.json")
    if not info:
        return None
    m = _read(d / "match.json", {}).get("info", {})
    me_pid = info["me"]["participantId"]
    me = next((p for p in m.get("participants", []) if p["participantId"] == me_pid), {})
    reviews = [_read(d / f"death_{x['index']:02d}_review.json") for x in info["deaths"]]
    notes = _read(d / "notes.json", {})
    return {
        "match_id": info["match_id"],
        "champion": display_name(info["me"]["championName"]),
        "champion_key": info["me"]["championName"],
        "position": (me.get("teamPosition") or "").lower(),
        "kda": f"{me.get('kills', '?')}/{me.get('deaths', '?')}/{me.get('assists', '?')}",
        "win": me.get("win"),
        "queue_id": m.get("queueId"),
        "duration": m.get("gameDuration"),
        "played": datetime.fromtimestamp(m["gameStartTimestamp"] / 1000).strftime("%b %d, %H:%M")
        if m.get("gameStartTimestamp") else "",
        "start_ts": m.get("gameStartTimestamp", 0),
        "patch": ".".join(m.get("gameVersion", "").split(".")[:2]),
        "deaths": len(info["deaths"]),
        "reviewed": sum(1 for r in reviews if r),
        "verdicts": [r["verdict"] if r else None for r in reviews],
        "tags": sorted({t for n in notes.values() for t in n.get("tags", [])}),
        "status": queue.get(info["match_id"], {}).get("status"),
    }


def match_detail(d: Path) -> dict:
    info = _read(d / "deaths.json")
    notes = _read(d / "notes.json", {})
    out = []
    for x in info["deaths"]:
        clips = x.get("clips") or {}
        if isinstance(clips, list):
            clips = {Path(c).stem.rsplit("_", 1)[-1]: Path(c).name for c in clips}
        out.append({
            "index": x["index"], "time_s": x["time_s"], "killer": display_name(x["killer"]),
            "killer_key": x["killer"], "assister_keys": list(x.get("assisters", [])),
            "assisters": [display_name(a) for a in x.get("assisters", [])],
            "position": x.get("position"),
            "clip_start_s": x.get("clip_start_s"),
            "clips": {k: Path(v).name for k, v in clips.items() if v},
            "review": _read(d / f"death_{x['index']:02d}_review.json"),
            "notes": notes.get(str(x["index"]), {}),
        })
    return {"match_id": info["match_id"], "champion": display_name(info["me"]["championName"]),
            "champion_key": info["me"]["championName"], "team_id": info["me"].get("teamId"), "deaths": out}


class Handler(BaseHTTPRequestHandler):
    clips_dir: Path

    def log_message(self, fmt, *args):  # keep the console quiet
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, p: Path):
        if not p.is_file():
            return self.send_error(404)
        size = p.stat().st_size
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        ctype = {".webm": "video/webm", ".js": "text/javascript", ".css": "text/css",
                 ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2",
                 ".woff": "font/woff"}.get(p.suffix, ctype)
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, size - int(b))
            end = int(b) if a and b else size - 1
            end = min(end, size - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        if p.suffix == ".html":
            self.send_header("Cache-Control", "no-cache")  # pick up a new build without a hard reload
        elif "assets" in p.parts:
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")  # file names carry a hash
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with p.open("rb") as f:
            f.seek(start)
            left = end - start + 1
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass  # the browser stops reading when you seek

    def _match_dir(self, mid: str) -> Path | None:
        if not SAFE.match(mid):
            return None
        d = self.clips_dir / mid
        return d if (d / "deaths.json").exists() else None

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        parts = [p for p in path.split("/") if p]
        if not parts:
            return self._file(WEBUI / "index.html")
        if parts[0] not in ("api", "clips") and len(parts) <= 3 and all(SAFE.match(x) for x in parts):
            f = WEBUI.joinpath(*parts)   # built assets (/assets/..., /favicon.svg) and fonts
            return self._file(f) if f.is_file() else self.send_error(404)
        if parts[:2] == ["api", "matches"]:
            queue = _read(self.clips_dir / "_queue.json", {})
            ms = [m for d in self.clips_dir.iterdir() if d.is_dir() and (m := match_summary(d, queue))]
            return self._json(sorted(ms, key=lambda m: -m["start_ts"]))
        if parts[:2] == ["api", "match"] and len(parts) == 3:
            d = self._match_dir(parts[2])
            return self._json(match_detail(d)) if d else self.send_error(404)
        if parts[0] == "clips" and len(parts) == 3 and SAFE.match(parts[2]):
            d = self._match_dir(parts[1])
            return self._file(d / parts[2]) if d and parts[2].endswith((".webm", ".jpg", ".md")) else self.send_error(404)
        self.send_error(404)

    def do_POST(self):
        parts = [p for p in urlparse(self.path).path.split("/") if p]
        if parts[:2] == ["api", "notes"] and len(parts) == 4 and parts[3].isdigit():
            d = self._match_dir(parts[2])
            if not d:
                return self.send_error(404)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            notes = _read(d / "notes.json", {})
            notes[parts[3]] = {
                "note": str(body.get("note", ""))[:10000],
                "tags": sorted({t.strip().lower()[:40] for t in body.get("tags", []) if t.strip()}),
                "agree": body.get("agree") if body.get("agree") in ("agree", "disagree", "unsure") else None,
                "updated": datetime.now().isoformat(timespec="seconds"),
            }
            (d / "notes.json").write_text(json.dumps(notes, indent=2), encoding="utf-8")
            return self._json(notes[parts[3]])
        self.send_error(404)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lan", action="store_true",
                    help="Also serve to other devices on your home network (phone, tablet). Anyone on that network can open it.")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    s = config.load()
    Handler.clips_dir = s.clips_dir
    s.clips_dir.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0" if args.lan else "127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    if args.lan:
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("8.8.8.8", 80))
            print(f"On your phone or tablet (same Wi-Fi): http://{sk.getsockname()[0]}:{args.port}")
    print(f"League Coach review page: {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
