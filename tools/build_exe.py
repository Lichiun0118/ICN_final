"""Build dist/LastZone.exe: one file with Python, Pygame and the game, server included.

    pip install -r requirements-build.txt
    python -m tools.build_exe

The game hosts rooms itself (Host Game), so this one file is all a player needs.
"""
from importlib.util import find_spec
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    missing = [name for name in ("PyInstaller", "pygame") if find_spec(name) is None]
    if missing:
        sys.exit(f"{', '.join(missing)} is not installed for {sys.executable}.\n"
                 "Install the build requirements into this Python first, or use the project's "
                 "virtual environment:\n"
                 "    .venv\\Scripts\\python.exe -m pip install -r requirements-build.txt\n"
                 "    .venv\\Scripts\\python.exe -m tools.build_exe")
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onefile", "--windowed",  # one .exe, no console window behind the game
        "--name", "LastZone",
        "--paths", str(ROOT),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        "--add-data", f"{ROOT / 'assets' / 'fonts'}{os.pathsep}assets/fonts",  # the game font
        # Imported lazily by client.main, so name them for the analysis.
        "--hidden-import", "client.game",
        "--hidden-import", "client.selftest",
        str(ROOT / "tools" / "lastzone.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    exe = ROOT / "dist" / ("LastZone.exe" if sys.platform == "win32" else "LastZone")
    print(f"Built {exe} ({exe.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
