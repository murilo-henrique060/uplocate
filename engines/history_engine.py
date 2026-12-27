import json
import os
import threading
import time
from pathlib import Path

from engines.icons_engine import IconsEngine

HOME_DIR = str(Path.home())
MAX_HISTORY_ITEMS = 50


def _default_history_path() -> Path:
    xdg_data = os.environ.get('XDG_DATA_HOME', '').strip()
    base = Path(xdg_data) if xdg_data else Path.home() / '.local' / 'share'
    return base / 'uplocate' / 'history.json'


class HistoryEngine:
    """Bounded local history store for recently selected files and folders."""

    _instance: 'HistoryEngine | None' = None

    @classmethod
    def get_instance(cls) -> 'HistoryEngine':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, history_file: Path | None = None, max_items: int = MAX_HISTORY_ITEMS):
        self._file = history_file or _default_history_path()
        self._max_items = max(1, max_items)
        self._lock = threading.Lock()
        self._icons = IconsEngine.get_instance()
        self._entries: list[dict] = self._load()

    def _load(self) -> list[dict]:
        if not self._file.is_file():
            return []
        try:
            raw = json.loads(self._file.read_text(encoding='utf-8'))
            if not isinstance(raw, list):
                return []
            entries: list[dict] = []
            seen: set[str] = set()
            for item in raw:
                if not isinstance(item, dict):
                    continue
                path = item.get('path')
                if not isinstance(path, str) or not path or path in seen:
                    continue
                if not os.path.exists(path):
                    continue
                seen.add(path)
                ts = item.get('timestamp', 0.0)
                entries.append({
                    'path': path,
                    'timestamp': float(ts) if isinstance(ts, (int, float)) else 0.0,
                })
                if len(entries) >= self._max_items:
                    break
            return entries
        except (OSError, ValueError, TypeError):
            return []

    def _save(self) -> None:
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file = self._file.with_suffix('.tmp')
            tmp_file.write_text(
                json.dumps(self._entries[:self._max_items], ensure_ascii=False),
                encoding='utf-8',
            )
            os.replace(tmp_file, self._file)
        except OSError:
            pass

    def add(self, path: str) -> None:
        """Record a selected path at the front of history, bounded to max_items."""
        if not path or not os.path.exists(path):
            return
        with self._lock:
            self._entries = [e for e in self._entries if e['path'] != path]
            self._entries.insert(0, {'path': path, 'timestamp': time.time()})
            del self._entries[self._max_items:]
            self._save()

    def get_recent(self, limit: int = 10) -> list[dict]:
        """Return up to `limit` existing recent entries formatted for Ulauncher."""
        limit = max(0, limit)
        if limit == 0:
            return []

        with self._lock:
            valid_entries = [e for e in self._entries if os.path.exists(e['path'])]
            if len(valid_entries) != len(self._entries):
                self._entries = valid_entries[:self._max_items]
                self._save()
            selected = self._entries[:limit]

        return [
            {
                'icon': self._icons.get_icon(entry['path']),
                'title': os.path.basename(entry['path']) or entry['path'],
                'description': (
                    entry['path'].replace(HOME_DIR, '~', 1)
                    if entry['path'].startswith(HOME_DIR)
                    else entry['path']
                ),
                'path': entry['path'],
                'is_dir': os.path.isdir(entry['path']),
            }
            for entry in selected
        ]
