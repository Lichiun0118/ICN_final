from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from client import assets


class AssetTests(unittest.TestCase):
    def test_source_tree_font_is_found(self):
        font = assets.asset("fonts", "jf-openhuninn-2.1.ttf")
        self.assertIsNotNone(font)
        self.assertTrue((font.parent / "jf-openhuninn-LICENSE.txt").is_file())
        self.assertIsNone(assets.asset("fonts", "missing.ttf"))

    def test_folder_next_to_the_exe_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "LastZone.exe"
            replacement = Path(folder) / "assets" / "fonts" / "jf-openhuninn-2.1.ttf"
            replacement.parent.mkdir(parents=True)
            replacement.write_bytes(b"swapped")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "executable", str(exe)):
                found = assets.asset("fonts", "jf-openhuninn-2.1.ttf")
                # Same file; Windows may spell the temp folder as an 8.3 short name (RUNNER~1).
                self.assertTrue(found.samefile(replacement))
                # Anything the folder lacks still comes from the next place.
                self.assertTrue(assets.asset("fonts", "jf-openhuninn-LICENSE.txt").is_file())


if __name__ == "__main__":
    unittest.main()
