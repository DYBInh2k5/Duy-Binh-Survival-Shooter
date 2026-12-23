from __future__ import annotations

import os
import sys
from pathlib import Path

WIDTH = 960
HEIGHT = 640
FPS = 60
TITLE = "Duy Binh Survival Shooter"

IS_WEB = sys.platform == "emscripten"

# Colors
WHITE = (245, 247, 250)
BLACK = (14, 16, 22)
BG_DARK = (24, 28, 36)
GRID_COLOR = (34, 40, 52)
RED = (235, 64, 52)
DARK_RED = (140, 28, 28)
GREEN = (56, 211, 153)
BLUE = (59, 130, 246)
CYAN = (34, 211, 238)
YELLOW = (250, 204, 21)
ORANGE = (249, 115, 22)
PURPLE = (168, 85, 247)
GRAY = (148, 163, 184)
DARK_GRAY = (30, 41, 59)

# Player settings
PLAYER_SIZE = 48
PLAYER_SPEED = 270.0  # pixels/sec
PLAYER_MAX_HP = 100
PLAYER_IFRAME_MS = 650
DASH_SPEED = 760.0
DASH_DURATION_MS = 160
DASH_COOLDOWN_MS = 1600

# Skill settings
BOMB_INITIAL = 3
BOMB_COOLDOWN_MS = 1500
SLOW_DURATION_MS = 4000
SLOW_COOLDOWN_MS = 10000
SLOW_FACTOR = 0.42

# Weapon definitions
WEAPONS = {
    "pistol": {
        "name": "Pistol",
        "cooldown_ms": 200,
        "bullet_speed": 640.0,
        "damage": 1,
        "pellets": 1,
        "spread_deg": 2.0,
        "color": YELLOW,
        "radius": 5,
    },
    "rapid": {
        "name": "Rapid SMG",
        "cooldown_ms": 85,
        "bullet_speed": 720.0,
        "damage": 1,
        "pellets": 1,
        "spread_deg": 6.5,
        "color": CYAN,
        "radius": 4,
    },
    "shotgun": {
        "name": "Shotgun",
        "cooldown_ms": 480,
        "bullet_speed": 600.0,
        "damage": 1,
        "pellets": 5,
        "spread_deg": 22.0,
        "color": ORANGE,
        "radius": 5,
    },
}

# Zombie variants
ZOMBIE_TYPES = {
    "normal": {
        "hp": 2,
        "speed": 105.0,
        "size": 42,
        "damage": 15,
        "score": 10,
        "color": RED,
    },
    "runner": {
        "hp": 1,
        "speed": 185.0,
        "size": 34,
        "damage": 10,
        "score": 15,
        "color": ORANGE,
    },
    "tank": {
        "hp": 7,
        "speed": 70.0,
        "size": 58,
        "damage": 25,
        "score": 40,
        "color": PURPLE,
    },
}


def resource_path(relative_path: str) -> str:
    """Resolve resource path for dev, PyInstaller (_MEIPASS), and Pygbag."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, relative_path)
    return str(Path(__file__).resolve().parent.parent / relative_path)
