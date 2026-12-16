"""Package the game for players without Python.

    pip install -r requirements-build.txt
    python -m tools.build_exe            # dist/LastZone/LastZone.exe + dist/LastZone/assets/
    python -m tools.build_exe --single   # dist/LastZone.exe with the assets inside

The default folder build keeps resources (fonts, licenses, later sounds or images) as plain
files in assets/ next to the .exe, so they can be swapped without rebuilding. Keep the two
together when sharing the folder. The game hosts rooms itself, so nothing else is needed.
"""
import argparse
from importlib.util import find_spec
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
NAME = "LastZone"
EXE = NAME + (".exe" if sys.platform == "win32" else "")
README = """Last Zone

Double-click {exe} to play. Keep the assets folder next to {exe}: it holds the game font
and its license. Host Game opens a room; friends on the same network choose Join Game and
type the address shown in the lobby. Allow {exe} on private networks if Windows Firewall asks.

雙擊 {exe} 開始遊戲。assets 資料夾要和 {exe} 放在一起，裡面是遊戲字體與授權。
選 Host Game 開房，同一區網的朋友選 Join Game 輸入大廳顯示的位址即可加入。
Windows 防火牆詢問時，請允許私人網路。
"""


def pyinstaller(distpath, extra):
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onefile", "--windowed",  # one .exe, no console window behind the game
        "--name", NAME,
        "--paths", str(ROOT),
        "--distpath", str(distpath),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        # Imported lazily by client.main, so name them for the analysis.
        "--hidden-import", "client.game",
        "--hidden-import", "client.selftest",
        *extra,
        str(ROOT / "tools" / "lastzone.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)


def size(path):
    files = [path] if path.is_file() else [item for item in path.rglob("*") if item.is_file()]
    return sum(item.stat().st_size for item in files) / 1e6


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--single", action="store_true",
                        help="put the assets inside the .exe instead of a folder next to it")
    args = parser.parse_args()
    missing = [name for name in ("PyInstaller", "pygame") if find_spec(name) is None]
    if missing:
        sys.exit(f"{', '.join(missing)} is not installed for {sys.executable}.\n"
                 "Install the build requirements into this Python first, or use the project's "
                 "virtual environment:\n"
                 "    .venv\\Scripts\\python.exe -m pip install -r requirements-build.txt\n"
                 "    .venv\\Scripts\\python.exe -m tools.build_exe")
    assets = ROOT / "assets"
    if args.single:
        pyinstaller(ROOT / "dist", ["--add-data", f"{assets}{os.pathsep}assets"])
        exe = ROOT / "dist" / EXE
        print(f"Built {exe} ({size(exe):.1f} MB, assets inside)")
        return
    folder = ROOT / "dist" / NAME
    if folder.exists():
        shutil.rmtree(folder)
    pyinstaller(folder, [])
    shutil.copytree(assets, folder / "assets")
    (folder / "README.txt").write_text(README.format(exe=EXE), encoding="utf-8")
    print(f"Built {folder} ({size(folder):.1f} MB)")
    for item in sorted(folder.iterdir()):
        print(f"  {item.name}{'/' if item.is_dir() else ''}  {size(item):.1f} MB")


if __name__ == "__main__":
    main()
