import json
import tempfile
import unittest
from pathlib import Path

from client import i18n
from client.i18n import ZH, tr
from client.settings import CHOICES, DEFAULTS, cycle, load, save
from shared import config as C


class SettingsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "LastZone" / "settings.json"

    def test_missing_file_gives_defaults_and_save_round_trips(self):
        self.assertEqual(load(self.path), DEFAULTS)
        settings = dict(DEFAULTS, language="zh", interp=160, fps=144, name="小明", port=6000)
        save(settings, self.path)
        self.assertEqual(load(self.path), settings)

    def test_malformed_values_fall_back_to_defaults(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({
            "language": "fr", "fps": 61, "interp": True, "prediction": "yes", "port": 70000,
            "name": "x" * (C.MAX_NAME + 1), "max_players": 9, "unknown": 1, "speed": 250,
        }), encoding="utf-8")
        loaded = load(self.path)
        self.assertEqual(loaded, dict(DEFAULTS, speed=250))
        self.path.write_text("not json", encoding="utf-8")
        self.assertEqual(load(self.path), DEFAULTS)

    def test_cycle_wraps_and_recovers_from_unknown_values(self):
        self.assertEqual(cycle("interp", "auto"), 50)
        self.assertEqual(cycle("interp", 160), "auto")
        self.assertEqual(cycle("fps", 75), CHOICES["fps"][0])

    def test_translation_and_context_keys(self):
        self.addCleanup(setattr, i18n, "language", "en")
        i18n.language = "en"
        self.assertEqual(tr("Ready|status"), "Ready")
        self.assertEqual(tr("Starting in {count}", count=3), "Starting in 3")
        i18n.language = "zh"
        self.assertEqual(tr("Ready|status"), "已準備")
        self.assertEqual(tr("Ready"), "準備")
        self.assertEqual(tr("Starting in {count}", count=3), "3 秒後開始")
        self.assertEqual(tr("Room is full."), "房間已滿。")  # server text, translated on display
        self.assertEqual(tr("Unknown text"), "Unknown text")
        # Every translation keeps the same {placeholders} as its English key.
        import string
        fields = lambda text: sorted(f for _, f, _, _ in string.Formatter().parse(text) if f)
        for key, value in ZH.items():
            self.assertEqual(fields(key.split("|")[0]), fields(value), key)


if __name__ == "__main__":
    unittest.main()
