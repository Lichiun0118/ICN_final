"""Short-lived per-user credentials for reopening the app after an interruption."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import time

from shared import config as C
from shared.protocol import ident


def session_path(host, port, name):
    root = Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") else Path.home() / ".cache"
    key = f"{host.casefold()}\n{port}\n{name.casefold()}".encode("utf-8")
    return root / "LastZone" / "sessions" / (hashlib.sha256(key).hexdigest() + ".json")


class ResumeStore:
    def __init__(self, path):
        self.path = path

    def read(self):
        try:
            with self.path.open(encoding="utf-8") as file:
                return json.loads(file.read(512))
        except (OSError, ValueError):
            return {}

    def load(self, now=None):
        now = time() if now is None else now
        data = self.read()
        if not isinstance(data, dict):
            return None
        token, stamp = data.get("token"), data.get("time")
        if not ident(token) or type(stamp) not in (int, float):
            return None
        if 0 <= now - stamp <= C.CONNECTION_TIMEOUT + C.RECONNECT_WINDOW + C.SESSION_SAVE_INTERVAL:
            return token
        self.remove(token)
        return None

    def save(self, token, now=None):
        temp_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=self.path.parent, mode="w", encoding="utf-8",
                                    delete=False) as file:
                temp_path = Path(file.name)
                json.dump({"token": token, "time": time() if now is None else now}, file)
            temp_path.replace(self.path)
        except OSError:
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def remove(self, token):
        try:
            data = self.read()
            if isinstance(data, dict) and token is not None and data.get("token") == token:
                self.path.unlink(missing_ok=True)
        except OSError:
            pass
