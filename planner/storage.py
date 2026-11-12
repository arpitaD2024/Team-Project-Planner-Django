"""Small JSON-file store with atomic replacement and process-local locking."""
import json
import os
import tempfile
import threading
from pathlib import Path

_LOCK = threading.RLock()
_EMPTY_STATE = {"users": {}, "teams": {}, "boards": {}, "tasks": {}}

class JsonStore:
    def __init__(self, path=None):
        project_root = Path(__file__).resolve().parent.parent
        self.path = Path(path) if path else project_root / "db" / "store.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def read(self):
        with _LOCK:
            if not self.path.exists():
                return json.loads(json.dumps(_EMPTY_STATE))
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                raise RuntimeError(f"Could not read data store: {exc}") from exc
            if not isinstance(data, dict) or any(k not in data for k in _EMPTY_STATE):
                raise RuntimeError("Data store has an invalid structure")
            return data

    def write(self, state):
        with _LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, temp_name = tempfile.mkstemp(prefix=".store-", suffix=".tmp", dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                    json.dump(state, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, self.path)
            except Exception:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
                raise

    def update(self, operation):
        with _LOCK:
            state = self.read()
            result = operation(state)
            self.write(state)
            return result
