"""Pull still frames (and minimap close-ups) out of a death clip with ffmpeg.

The clips are webm with a variable frame rate (~29 fps), and seeking with -ss is unreliable on
them, so we read each frame's timestamp first and then select frames by index.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import layout

# Where the minimap, your champion panel and the scoreboard side panels are depends on the
# player's window size and HUD scale: leaguecoach/layout.py finds them per clip. Output widths:
CROPS = {"minimap": ("minimap", 680), "minimap_seq": ("minimap", 480), "hud": ("hud", 860)}
SIDES_WIDTH = 520
FRAME_WIDTH = 1568


@dataclass
class Frame:
    t_rel: float     # seconds relative to the death (negative = before)
    game_s: float    # game clock
    path: Path
    kind: str        # "full" or "minimap"


def frame_times(clip: Path) -> list[float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time",
         "-of", "csv=p=0", str(clip)],
        capture_output=True, text=True, check=True,
    ).stdout
    return sorted(float(x) for x in out.split() if x.strip())


def _video_size(clip: Path) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
         "-of", "csv=p=0", str(clip)], capture_output=True, text=True, check=True,
    ).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def extract(clip: Path, clip_start_s: float, death_s: float, rel_times: list[float], out_dir: Path,
            kind: str = "full") -> list[Frame]:
    """Save one JPEG per requested time (seconds relative to the death)."""
    pts = frame_times(clip)
    if not pts:
        raise RuntimeError(f"No video frames in {clip}")
    picks: list[tuple[int, float]] = []
    for rel in rel_times:
        target = death_s + rel - clip_start_s           # seconds into the clip
        if target < pts[0] - 0.5 or target > pts[-1] + 0.5:
            continue
        idx = min(range(len(pts)), key=lambda i: abs(pts[i] - target))
        if not picks or picks[-1][0] != idx:
            picks.append((idx, rel))
    if not picks:
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"{clip.stem}_{kind}"
    for old in out_dir.glob(f"{tag}_*.jpg"):
        old.unlink()
    select = "+".join(f"eq(n\\,{i})" for i, _ in picks)
    lay = layout.for_clip(clip) if kind in CROPS or kind == "sides" else None

    def crop(r):
        x, y, w, h = r
        return f"crop={w}:{h}:{x}:{y}"

    if kind == "sides":
        fc = (f"[0:v:0]select='{select}',split[a][b];[a]{crop(lay.side_l)}[l];[b]{crop(lay.side_r)}[r];"
              f"[l][r]hstack,scale={SIDES_WIDTH}:-1[out]")
    elif kind in CROPS:
        region, width = CROPS[kind]
        fc = f"[0:v:0]select='{select}',{crop(getattr(lay, region))},scale={width}:-1[out]"
    else:
        fc = f"[0:v:0]select='{select}',scale={FRAME_WIDTH}:-2[out]"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", fc, "-map", "[out]",
         "-fps_mode", "passthrough", "-q:v", "3", str(out_dir / f"{tag}_%03d.jpg")],
        check=True,
    )
    frames = []
    for n, (idx, rel) in enumerate(picks, start=1):
        p = out_dir / f"{tag}_{n:03d}.jpg"
        if p.exists():
            frames.append(Frame(t_rel=rel, game_s=clip_start_s + pts[idx], path=p, kind=kind))
    return frames


def schedule(start_rel: float, end_rel: float, coarse_step: float, fine_from: float, fine_step: float) -> list[float]:
    """Times relative to the death: sparse early in the window, dense in the final seconds."""
    times, t = [], start_rel
    while t < fine_from - 1e-6:
        times.append(round(t, 2))
        t += coarse_step
    t = fine_from
    while t <= end_rel + 1e-6:
        times.append(round(t, 2))
        t += fine_step
    return times
