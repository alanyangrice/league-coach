"""Settings, read from environment variables or a local .env file (never committed)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Platform routing value (e.g. na1) -> regional routing value used by Match-V5 / Account-V1.
REGIONS = {
    "na1": "americas", "br1": "americas", "la1": "americas", "la2": "americas",
    "euw1": "europe", "eun1": "europe", "tr1": "europe", "ru": "europe", "me1": "europe",
    "kr": "asia", "jp1": "asia",
    "oc1": "sea", "sg2": "sea", "tw2": "sea", "vn2": "sea",
}


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    riot_api_key: str
    riot_id: str          # "GameName#TAG"
    platform: str         # e.g. "na1"
    league_dir: Path
    clips_dir: Path
    pre_death_seconds: float
    post_death_seconds: float
    fps: int
    width: int
    height: int

    @property
    def region(self) -> str:
        return REGIONS[self.platform.lower()]


def load() -> Settings:
    _load_dotenv(ROOT / ".env")
    return Settings(
        riot_api_key=os.environ.get("RIOT_API_KEY", ""),
        riot_id=os.environ.get("RIOT_ID", ""),
        platform=os.environ.get("RIOT_PLATFORM", "na1"),
        league_dir=Path(os.environ.get("LEAGUE_DIR", r"C:\Riot Games\League of Legends")),
        clips_dir=Path(os.environ.get("CLIPS_DIR", str(ROOT / "clips"))),
        pre_death_seconds=float(os.environ.get("PRE_DEATH_SECONDS", "45")),
        post_death_seconds=float(os.environ.get("POST_DEATH_SECONDS", "2")),
        fps=int(os.environ.get("CLIP_FPS", "30")),
        width=int(os.environ.get("CLIP_WIDTH", "1920")),
        height=int(os.environ.get("CLIP_HEIGHT", "1080")),
    )
