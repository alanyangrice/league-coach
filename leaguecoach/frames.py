"""Pull still frames (and minimap close-ups) out of a death clip with ffmpeg.

The clips are webm with a variable frame rate (~29 fps), and seeking with -ss is unreliable on
them, so we read each frame's timestamp first and then select frames by index.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

# Minimap position in a 3440x1440 recording (bottom-right corner of the HUD).
MINIMAP = (3085, 1080, 340, 340)  # x, y, w, h at the recording's native size
# Your champion's panel (bottom-left): portrait, HP/mana, stats, abilities with cooldown numbers,
# summoner spells. At 1568 px wide these digits are ~8 px tall, so we also send this crop at 2x.
HUD = (0, 1115, 430, 165)
# Scoreboard side panels (both teams): every player's level, HP, ult and summoner spells, and
# respawn timers. Left = blue team, right = red team.
SIDE_L, SIDE_R = (0, 170, 130, 700), (3310, 170, 130, 700)
CROPS = {"minimap": (MINIMAP, 680), "minimap_seq": (MINIMAP, 480), "hud": (HUD, 860)}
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
    w, h = _video_size(clip)
    sx, sy = w / 3440, h / 1440

    def crop(r):
        return f"crop={int(r[2] * sx)}:{int(r[3] * sy)}:{int(r[0] * sx)}:{int(r[1] * sy)}"

    if kind == "sides":
        fc = (f"[0:v:0]select='{select}',split[a][b];[a]{crop(SIDE_L)}[l];[b]{crop(SIDE_R)}[r];"
              f"[l][r]hstack,scale=520:-1[out]")
    elif kind in CROPS:
        region, width = CROPS[kind]
        fc = f"[0:v:0]select='{select}',{crop(region)},scale={width}:-1[out]"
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
