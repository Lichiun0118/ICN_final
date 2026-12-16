"""Find the game's resource files (fonts, and later sounds or images).

Searched in order:
1. `assets/` next to LastZone.exe: the folder build keeps resources outside the .exe so they
   can be replaced without rebuilding.
2. `assets/` unpacked from the .exe itself (sys._MEIPASS): the single-file build.
3. `assets/` in the source tree, when running with `python -m client.main`.
"""
from pathlib import Path
import sys


def roots():
    found = []
    if getattr(sys, "frozen", False):
        found.append(Path(sys.executable).resolve().parent / "assets")
    if hasattr(sys, "_MEIPASS"):
        found.append(Path(sys._MEIPASS) / "assets")
    found.append(Path(__file__).resolve().parents[1] / "assets")
    return found


def asset(*parts):
    """Path of the first copy of a resource that exists, or None."""
    return next((root.joinpath(*parts) for root in roots() if root.joinpath(*parts).is_file()), None)
