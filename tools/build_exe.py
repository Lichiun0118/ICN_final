"""Build dist/LastZone.exe: one file with Python, Pygame and the game, server included.

    pip install -r requirements-build.txt
    python -m tools.build_exe

The game hosts rooms itself (Host Game), so this one file is all a player needs.
"""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onefile", "--windowed",  # one .exe, no console window behind the game
        "--name", "LastZone",
        "--paths", str(ROOT),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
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
