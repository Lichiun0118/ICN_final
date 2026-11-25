from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from client.reconnect import ResumeStore


class ResumeStoreTests(unittest.TestCase):
    def test_restore_expire_and_remove_only_matching_session(self):
        with TemporaryDirectory() as directory:
            store = ResumeStore(Path(directory) / "sessions" / "test.json")
            token = "a" * 24
            store.save(token, now=100)
            self.assertEqual(store.load(now=104), token)
            store.remove("b" * 24)
            self.assertEqual(store.load(now=104), token)
            self.assertIsNone(store.load(now=150))
            self.assertFalse(store.path.exists())
