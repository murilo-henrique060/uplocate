import logging
import os
from typing import Any
from pathlib import Path
from subprocess import run
from json import dumps as json_dumps

from engines.preferences_engine import PreferencesEngine

logger = logging.getLogger(__name__)

HOME_DIR = str(Path.home())

class SearchEngine:
    """Files and Folders Search Engine based on plocate 

    Methods:
        search(query, limit) -> list[str]: Search files and folders
    """
    def __init__(self):
        self.prefs = PreferencesEngine.get_instance()

    def __sanitize_query(self, query: str) -> str:
        """Sanitize search query to prevent unautorized terminal execution

        Args:
            query (str): search string

        Returns:
            str: sanitized query
        """
        return json_dumps(query)

    def __search(self, query: str) -> list[str]:
        """Search files and folders based of an query string, with a hard limit specified by uplocate_nload
        
        Args:
            query (str): query string used on search

        Returns:
            list[str]: list of paths returned
        """
        query = self.__sanitize_query(query)
        limit = self.prefs.get_pref('uplocate_nload')

        data = run(f'plocate -l {limit} -i {query}', shell=True, capture_output=True, text=True)
        logger.debug(data)
        return data.stdout.split('\n')

    def __rank(self, paths: list[str], query: str) -> list[str]:
        """Filter, Rank and Select paths based on uplocate_norows

        The paths are ranked based on:
        1. Non empty paths (those are filtered)
        2. If it is exact match
        3. Used paths (used in the last 30 days) (TODO)
        4. Recently used paths (ordered by closest) (TODO)
        5. If ends with the query
        6. If it starts with the query
        7. Paths inside home directory
        8. Other paths

        Args:
            paths (list[str]): candidate paths to show up to the user
            query (str): used to evaluate response
        Returns:
            list[str]: paths in order to be shown
        """
        limit = int(self.prefs.get_pref('uplocate_norows'))
        query = query.lower()
        paths = list(filter(lambda p: len(p), paths))
        
        weights = {}
        def get_weight(p: str):
            if p in weights:
                return weights[p]

            p = p.lower()
            fullpath = Path(p).parts
            fullname = fullpath[-1]

            w = 0

            # Prefers files inside the home director
            if p.startswith(HOME_DIR) and not Path(p.removeprefix(HOME_DIR)).parts[1].startswith('.'):
                w += 1

            if fullname.startswith(query):
                w += len(query)/len(fullname)

            weights[p] = w
            return w

        paths.sort(key=get_weight, reverse=True)
        paths = [f"{p}" for p in paths]
        return paths[:limit]

    def __parse(self, paths: list[str]) -> list[dict]:
        """Select the number of itens specified on uplocate_norows, and parse the output.

        Args:
            paths (list[str]): list of ordered candidate paths

        Returns:
            dict: Formatted information of the search, items, and number of itens not shown in the search
        """
        for p in paths:
            logger.debug(f'{p} - {Path(p).is_dir()} | {os.path.isdir(p)}')

        return [{
            'icon': 'images/folder.png' if (Path(p)).is_dir() else 'images/file.png',
            'title': p.split('/')[-1],
            'description': p.replace(HOME_DIR, '~')
        } for p in paths]


    def search(self, query: str) -> list[dict]:
        """Search files and folders based of an query string

        Args:
            query (str): query string used on search

        Returns:
            list[dict]: list of items returned, with icon, path and fullpath
        """
        result = self.__search(query)
        top = self.__rank(result, query)
        return self.__parse(top)