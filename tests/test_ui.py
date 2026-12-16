"""Headless render smoke test. Requires the same Pygame package as the app."""
from importlib.util import find_spec
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("pygame"), "Pygame is unavailable in this Python environment.")
class ScreenTest(unittest.TestCase):
    def test_draw_all_screens(self):
        import pygame as pg

        from client.game import Game
        from client.game_client import GameClient
        from shared.protocol import PLAYING, RESULTS

        import tempfile

        from client import i18n
        from client.settings import load

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        settings_file = os.path.join(folder.name, "settings.json")
        self.addCleanup(setattr, i18n, "language", "en")
        with patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy", "LASTZONE_SETTINGS": settings_file}):
            args = SimpleNamespace(name="Alice", host="127.0.0.1", port=5000, csv=None,
                                   test_mode=True, delay=100, loss=10, reorder=False)
            game = Game(args)
            self.addCleanup(pg.quit)
            from client.ui.theme import GAME_FONT
            self.assertEqual(game.renderer.view.family, str(GAME_FONT))  # the bundled font loads
            self.addCleanup(game.drop_client)
            for size in ((790, 500), (1280, 800)):
                game.window = pg.display.set_mode(size, pg.RESIZABLE)
                for language in ("en", "zh"):
                    i18n.language = language
                    for page in ("menu", "join", "hostgame", "settings", "lost"):
                        game.page = page
                        game.renderer.draw(game, 1)
            # Settings cycle, persist, and come back on the next start.
            game.page = "settings"
            for key in ("language", "set:prediction", "set:interp", "set:fps", "set:max_players"):
                game.action(key if key.startswith("set:") else "set:" + key, 1)
            saved = load()
            self.assertEqual((saved["language"], saved["prediction"], saved["interp"], saved["fps"],
                              saved["max_players"]), ("zh", False, 50, 120, 2))
            self.assertEqual(game.room_rules().max_players, 2)
            i18n.language = "en"
            game.client = GameClient("127.0.0.1", 5000, "Alice")
            game.client.id = game.client.host = 1
            game.client.lobby = [[1, "Alice", 0, True, True], [2, "Bob", 1, True, True]]
            game.page = "lobby"
            game.renderer.draw(game, 1)
            # Chat: Enter opens the field, typed text goes there, Enter sends it as CHAT.
            game.client.status = "connected"
            game.client.chat.receive({"n": 1, "from": 2, "name": "Bob", "text": "準備好了 gl"}, 1)
            game.keydown(pg.K_RETURN, 1)
            game.edit("hi")
            self.assertEqual((game.focus, game.chat_text), ("chat", "hi"))
            game.renderer.draw(game, 1)
            game.keydown(pg.K_RETURN, 1)
            self.assertIsNone(game.focus)
            self.assertTrue(any(m.message["t"] == "CHAT" and m.message["text"] == "hi"
                                for m in game.client.reliable.pending.values()))
            game.client.adopt(2, PLAYING)
            state = {"time": 0, "left": 150000, "stage": 0, "next": 20000,
                     "zone": [500, 350, 300],
                     "p": [[1, 500, 450, 100, 100, 3], [2, 265, 255, 96, 100, 11]],  # Bob knocked back
                     "i": [[1, 0, 460, 440], [2, 1, 480, 460]], "rates": [200, 100]}
            game.client.state = state
            game.client.interpolation.push(state, 1)
            game.page = "match"
            game.renderer.draw(game, 1)
            game.focus = "chat"  # typing in a match stops movement keys and shows the field
            game.renderer.draw(game, 1)
            game.focus = None
            game.client.history.sample(1, game.client, True)
            game.client.history.sample(2, game.client, True)
            game.overlay = True  # F3: numbers and live graphs
            game.renderer.draw(game, 2)
            game.client.adopt(3, RESULTS)
            game.client.result = {"winners": [1], "ranks": [[1, 1, 42100, 60], [2, 2, 42000, 0]]}
            game.page = "results"
            game.renderer.draw(game, 1)
