"""Where the minimap, your champion panel and the scoreboard side panels are in a recording.

Recordings are the size of the player's game window, which differs from PC to PC (a 1920x1080
laptop, a 2560x1440 monitor, a 3440x1440 ultrawide), and the replay HUD can be scaled in the game
settings. The HUD is drawn in screen corners and scales with the window's height (or its width on
screens narrower than 16:9), so this module:

1. predicts each region from the clip size, using positions measured on a 3440x1440 recording
   at full replay HUD scale, then
2. finds the minimap and the champion panel in a real frame by matching reference images
   (assets/ref_*.png) over a range of sizes, which also covers other HUD scale settings, and
3. caches the result next to the clip as <clip>.layout.json.

    python -m leaguecoach.layout clips/NA1_123/death_01_07-22_team.webm   # print and save one
"""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ASSETS = Path(__file__).parent / "assets"
REF_W, REF_H = 3440, 1440
# Regions at the reference size, as (x, y, w, h). Positions are kept relative to the corner each
# one is drawn from, so they move correctly on other aspect ratios.
REF = {
    "minimap": (3085, 1080, 340, 340),    # bottom-right
    "hud": (0, 1106, 412, 182),           # bottom-left: portrait, HP, cooldowns, summoners
    "side_l": (0, 120, 130, 780),         # left edge: blue team cards (a little extra height, in case
                                          # other screen shapes place them slightly differently)
    "side_r": (3310, 120, 130, 780),      # right edge: red team cards
}
MIN_SCORE = 0.45   # below this a match is not trusted and the prediction is used


@dataclass
class Layout:
    width: int
    height: int
    minimap: tuple[int, int, int, int]
    hud: tuple[int, int, int, int]
    side_l: tuple[int, int, int, int]
    side_r: tuple[int, int, int, int]
    source: str            # "detected", "partly detected" or "predicted"
    scores: dict


def ui_scale(w: int, h: int) -> float:
    """How much bigger the HUD is than on the 1440 p reference (League scales by height, or by
    width below 16:9)."""
    return min(h, w * 9 / 16) / REF_H


def _place(name: str, w: int, h: int, s: float) -> tuple[int, int, int, int]:
    x, y, rw, rh = REF[name]
    rw, rh = rw * s, rh * s
    if name == "minimap":
        x, y = w - (REF_W - REF["minimap"][0]) * s, h - (REF_H - REF["minimap"][1]) * s
    elif name == "hud":
        x, y = 0, h - (REF_H - REF["hud"][1]) * s
    elif name == "side_l":
        x, y = 0, y * s
    else:
        x, y = w - rw, y * s
    return int(round(x)), int(round(y)), int(round(rw)), int(round(rh))


def predict(w: int, h: int, hud_scale: float = 1.0, minimap_scale: float = 1.0) -> Layout:
    s = ui_scale(w, h)
    return Layout(w, h, _place("minimap", w, h, s * minimap_scale), _place("hud", w, h, s * hud_scale),
                  _place("side_l", w, h, s * hud_scale), _place("side_r", w, h, s * hud_scale),
                  "predicted", {})


# ---------- matching ----------
def _ncc_best(img, tpl):
    """Best normalized cross-correlation of tpl inside img (both 2-D float arrays). Returns (score, y, x)."""
    import numpy as np
    th, tw = tpl.shape
    ih, iw = img.shape
    if th > ih or tw > iw:
        return -1.0, 0, 0
    t = tpl - tpl.mean()
    tnorm = np.sqrt((t * t).sum()) or 1.0
    fh, fw = ih + th, iw + tw
    F = np.fft.rfft2(img, (fh, fw)) * np.conj(np.fft.rfft2(t, (fh, fw)))
    num = np.fft.irfft2(F, (fh, fw))[: ih - th + 1, : iw - tw + 1]
    ii = np.pad(img, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ii2 = np.pad(img * img, ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    def box(a):
        return a[th:, tw:] - a[:-th, tw:] - a[th:, :-tw] + a[:-th, :-tw]
    n = th * tw
    s1, s2 = box(ii), box(ii2)
    var = np.maximum(s2 - s1 * s1 / n, 1e-6)
    score = num / (np.sqrt(var) * tnorm)
    k = int(np.argmax(score))
    y, x = divmod(k, score.shape[1])
    return float(score[y, x]), y, x


def _find(frame, name: str, guess: tuple[int, int, int, int], region: tuple[int, int, int, int]):
    """Search for the reference image of `name` near its predicted size. Returns (rect, score)."""
    import numpy as np
    from PIL import Image
    ref = Image.open(ASSETS / f"ref_{name}.png").convert("L")
    rx0, ry0, rx1, ry1 = region
    crop = frame.crop(region)
    work = 110 / ref.width                     # match with the template about 110 px wide
    tpl = np.asarray(ref.resize((max(8, int(ref.width * work)), max(8, int(ref.height * work)))), dtype=float)

    def attempt(f):
        k = work * ref.width / (guess[2] * f)  # downscale applied to the frame for this size
        img = np.asarray(crop.resize((max(1, int(crop.width * k)), max(1, int(crop.height * k)))), dtype=float)
        score, y, x = _ncc_best(img, tpl)
        return score, f, (int(rx0 + x / k), int(ry0 + y / k), int(round(ref.width * f * guess[2] / ref.width)),
                          int(round(ref.height * guess[2] * f / ref.width)))
    # Coarse sizes first (HUD scale settings run from about half size to full), then refine.
    best = max((attempt(f) for f in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25)), key=lambda r: r[0])
    for step in (0.04, 0.015):
        best = max([best, attempt(best[1] - step), attempt(best[1] + step)], key=lambda r: r[0])
    return best[2], best[0]


def _frame(clip: Path, at: float):
    from PIL import Image
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-i", str(clip), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    import io
    return Image.open(io.BytesIO(out)).convert("L")


def detect(clip: Path, hud_scale: float = 1.0, minimap_scale: float = 1.0) -> Layout:
    from .frames import _video_size
    w, h = _video_size(clip)
    lay = predict(w, h, hud_scale, minimap_scale)
    found: dict[str, tuple] = {}
    scores: dict[str, float] = {}
    for at in (20.0, 35.0, 5.0):               # a few moments, in case one is a loading or dead screen
        try:
            fr = _frame(clip, at)
        except subprocess.CalledProcessError:
            continue
        for name, region in (("minimap", (int(w * 0.55), int(h * 0.4), w, h)),
                             ("hud", (0, int(h * 0.5), int(w * 0.45), h))):
            if name in found:
                continue
            rect, score = _find(fr, name, getattr(lay, name), region)
            scores[name] = round(max(score, scores.get(name, -1)), 3)
            if rect and score >= MIN_SCORE:
                found[name] = rect
        if len(found) == 2:
            break
    if "minimap" in found:
        lay.minimap = found["minimap"]
    if "hud" in found:
        lay.hud = found["hud"]
        # The side panels follow the same HUD scale as the champion panel.
        s = lay.hud[2] / REF["hud"][2]
        lay.side_l, lay.side_r = _place("side_l", w, h, s), _place("side_r", w, h, s)
    lay.source = "detected" if len(found) == 2 else "partly detected" if found else "predicted"
    lay.scores = scores
    return lay


def for_clip(clip: Path) -> Layout:
    """The cached layout of a clip, detecting it on first use."""
    cache = clip.with_suffix(".layout.json")
    if cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        return Layout(**{**d, **{k: tuple(d[k]) for k in REF}})
    lay = detect(clip)
    cache.write_text(json.dumps(asdict(lay), indent=1), encoding="utf-8")
    return lay


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        p = Path(arg)
        lay = detect(p)
        p.with_suffix(".layout.json").write_text(json.dumps(asdict(lay), indent=1), encoding="utf-8")
        print(p.name, json.dumps(asdict(lay)))
