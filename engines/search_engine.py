import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run

from engines.icons_engine import IconsEngine
from engines.preferences_engine import PreferencesEngine

HOME_DIR = str(Path.home())
HOME_PREFIX = HOME_DIR.rstrip('/') + '/'


class SearchEngine:
    """Files and Folders Search Engine based on plocate.

    Methods:
        search(query) -> list[dict]: Search files and folders
    """

    def __init__(self):
        self.prefs = PreferencesEngine.get_instance()
        self.icons = IconsEngine.get_instance()

    def _get_int_pref(self, key: str, default: int) -> int:
        val = self.prefs.get_pref(key)
        if hasattr(val, 'value'):
            val = val.value
        try:
            return max(1, int(val))
        except (TypeError, ValueError):
            return default

    def __run_plocate(self, limit: int, patterns: list[str]) -> list[str]:
        cmd = ['plocate', '-l', str(limit), '-i', '--', *patterns]
        data = run(cmd, capture_output=True, text=True)
        if not data.stdout:
            return []
        return [line for line in data.stdout.splitlines() if line]

    def __search_home(self, query: str, limit: int) -> list[str]:
        """Search only visible folders/files inside HOME_DIR."""
        paths = self.__run_plocate(limit, [f'{HOME_PREFIX}[!.]*', query])
        home_len = len(HOME_DIR.rstrip('/'))
        return [p for p in paths if p.startswith(HOME_PREFIX) and '/.' not in p[home_len:]]

    def __search_filesystem(self, query: str, limit: int) -> list[str]:
        """Search the rest of the filesystem outside HOME_DIR."""
        paths = self.__run_plocate(limit, [query])
        return [p for p in paths if not p.startswith(HOME_PREFIX) and p != HOME_DIR]

    def __search(self, query: str) -> list[str]:
        """Run two bounded searches in parallel: visible HOME_DIR and the rest of the filesystem."""
        total_limit = self._get_int_pref('uplocate_nload', 100)
        home_limit = max(1, total_limit // 2)
        fs_limit = max(1, total_limit - home_limit)

        with ThreadPoolExecutor(max_workers=2) as pool:
            home_future = pool.submit(self.__search_home, query, home_limit)
            fs_future = pool.submit(self.__search_filesystem, query, fs_limit)
            home_results = home_future.result()
            fs_results = fs_future.result()

        return list(dict.fromkeys(home_results + fs_results))

    def __rank(self, paths: list[str], query: str) -> list[str]:
        """Filter, rank, and select paths based on uplocate_norows."""
        limit = self._get_int_pref('uplocate_norows', 5)
        query_lower = query.lower()
        home_prefix_lower = HOME_PREFIX.lower()
        home_len = len(HOME_DIR.rstrip('/'))

        weights: dict[str, float] = {}

        def get_weight(path: str) -> float:
            if path in weights:
                return weights[path]

            p_lower = path.lower()
            fullname = os.path.basename(p_lower)
            stem, _ = os.path.splitext(fullname)
            name_len = max(len(fullname), 1)

            w = 0.0

            # Prefer visible paths inside the home directory
            if p_lower.startswith(home_prefix_lower) and '/.' not in p_lower[home_len:]:
                w += 2.0

            if fullname == query_lower:
                w += 3.5
            elif stem == query_lower:
                w += 3.0
            elif fullname.startswith(query_lower):
                w += 1.5 + len(query_lower) / name_len
            elif fullname.endswith(query_lower):
                w += 1.0 + len(query_lower) / name_len
            elif query_lower in fullname:
                w += 0.5 + len(query_lower) / name_len

            # Slightly prefer shallower paths as a tie-breaker
            w -= 0.01 * p_lower.count('/')

            weights[path] = w
            return w

        paths.sort(key=get_weight, reverse=True)
        return paths[:limit]

    def __parse(self, paths: list[str]) -> list[dict]:
        """Select the number of itens specified on uplocate_norows, and parse the output."""
        return [{
            'icon': self.icons.get_icon(p),
            'title': os.path.basename(p) or p,
            'description': p.replace(HOME_DIR, '~', 1) if p.startswith(HOME_DIR) else p,
            'path': p,
            'is_dir': os.path.isdir(p),
        } for p in paths]

    def search(self, query: str) -> list[dict]:
        """Search files and folders based on a query string."""
        query = query.strip()
        if not query:
            return []

        result = self.__search(query)
        top = self.__rank(result, query)
        return self.__parse(top)
