"""Player settings, saved per user so the game opens the way it was left."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from shared import config as C

# Each setting cycles through these presets in the menus.
CHOICES = {
    "language": ("en", "zh"),
    "fps": (60, 120, 144),
    "quality": ("low", "medium", "high"),
    "interp": ("auto", 50, 100, 160),
    "delay": C.SIM_DELAYS,
    "loss": C.SIM_LOSSES,
    "max_players": tuple(range(C.MIN_PLAYERS, C.MAX_PLAYERS + 1)),
    "duration": (60, 90, 150, 300),
    "speed": (150, 200, 250),
    "damage": (5, 10, 15, 25),
}
DEFAULTS = {
    "language": "en", "overlay": False, "fullscreen": False, "fps": 60, "quality": "high",
    "prediction": True, "interp": "auto",
    "test_mode": False, "delay": 0, "loss": 0, "reorder": False,
    "name": "", "host": C.LOCAL_HOST, "port": C.PORT,
    "max_players": C.MAX_PLAYERS, "duration": C.MATCH_DURATION,
    "speed": int(C.MOVE_SPEED), "damage": int(C.ZONE_DAMAGE),
}


def settings_path():
    if os.environ.get("LASTZONE_SETTINGS"):
        return Path(os.environ["LASTZONE_SETTINGS"])
    root = Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") else Path.home() / ".cache"
    return root / "LastZone" / "settings.json"


def valid(key, value):
    if key in CHOICES:
        return value in CHOICES[key] and type(value) is type(DEFAULTS[key]) or (
            key == "interp" and type(value) is int and value in CHOICES[key])
    if key == "port":
        return type(value) is int and 1 <= value <= 65535
    if key == "name":
        return type(value) is str and len(value) <= C.MAX_NAME
    if key == "host":
        return type(value) is str and len(value) <= 253
    return type(value) is type(DEFAULTS[key])


def load(path=None):
    """Saved settings over the defaults; anything missing or malformed keeps its default."""
    settings = dict(DEFAULTS)
    try:
        with (path or settings_path()).open(encoding="utf-8") as file:
            saved = json.loads(file.read(16384))
    except (OSError, ValueError):
        return settings
    if isinstance(saved, dict):
        settings.update({key: value for key, value in saved.items()
                         if key in DEFAULTS and valid(key, value)})
    return settings


def save(settings, path=None):
    path = path or settings_path()
    data = {key: settings[key] for key in DEFAULTS if key in settings}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False,
                                suffix=".tmp") as file:
            json.dump(data, file, ensure_ascii=False, indent=1)
        os.replace(file.name, path)
    except OSError:
        pass  # Settings are a convenience; never stop the game over them.


def cycle(key, value):
    options = CHOICES[key]
    return options[(options.index(value) + 1) % len(options)] if value in options else options[0]
