"""`--self-test`: prove a build works end to end without a person at the keyboard.

Checks the bundled font loads, hosts a room from the game menu, joins it over real UDP (key
exchange included), sends a chat message and waits for the server to echo it, drawing every
frame along the way. Exits with 0 on success, 2 if the font is missing, 1 otherwise. The packaged .exe has no console, so CI reads the exit code instead.
"""
import os
import socket
import tempfile
import time
from types import SimpleNamespace

LIMIT = 10.0  # seconds


def free_port():
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


def run():
    # Keep the user's own settings and saved sessions untouched.
    folder = tempfile.TemporaryDirectory()
    saved = {key: os.environ.get(key) for key in ("LOCALAPPDATA", "LASTZONE_SETTINGS")}
    os.environ["LOCALAPPDATA"] = folder.name
    os.environ["LASTZONE_SETTINGS"] = os.path.join(folder.name, "settings.json")
    try:
        return play()
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        folder.cleanup()


def play():
    from client.game import Game

    args = SimpleNamespace(name="SelfTest", host=None, port=free_port(), csv=None,
                           test_mode=False, delay=0, loss=0, reorder=False)
    game = Game(args)
    try:
        from client.ui.theme import GAME_FONT
        if game.renderer.view.family != str(GAME_FONT):
            return 2  # the bundled font is missing from this build
        start = time.perf_counter()
        game.page = "hostgame"
        game.begin_hosting(start)
        said = False
        while time.perf_counter() - start < LIMIT:
            now = time.perf_counter()
            game.update(now)
            game.renderer.draw(game, now)
            client = game.client
            if client is None:
                return 1  # hosting or joining failed
            if game.page == "lobby" and client.status == "connected" and not said:
                said = client.say("self test", now) is not None
            if any(line[3] == "self test" for line in client.chat.lines):
                return 0
            time.sleep(0.01)
        return 1
    finally:
        game.drop_client()
        game.stop_hosting()
        import pygame as pg
        pg.quit()
