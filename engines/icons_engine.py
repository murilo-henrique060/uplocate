import configparser
import mimetypes
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

DEFAULT_FOLDER_ICON = 'images/folder.png'
DEFAULT_FILE_ICON = 'images/file.png'

ICON_EXTENSIONS = ('.png', '.svg', '.xpm')
EXT_PRIORITY = {ext: idx for idx, ext in enumerate(ICON_EXTENSIONS)}
RELEVANT_CONTEXTS = {'places', 'mimetypes', 'filesystems'}


class IconsEngine:
    """Resolves file and folder paths to desktop theme icons using only stdlib."""

    _instance: 'IconsEngine | None' = None

    @classmethod
    def get_instance(cls, icon_size: int = 64) -> 'IconsEngine':
        if cls._instance is None:
            cls._instance = cls(icon_size=icon_size)
        return cls._instance

    def __init__(self, icon_size: int = 64):
        self.icon_size = icon_size
        self._icon_dirs = self._get_icon_dirs()
        self._index_cache: dict[str, tuple[list[str], list[str], dict[str, tuple[int, int, bool, str]]]] = {}
        self._theme_maps: dict[str, dict[str, str]] = {}
        self._themes = self._resolve_theme_chain(self._detect_root_themes())

    def _get_icon_dirs(self) -> list[Path]:
        candidates = [
            Path.home() / '.local' / 'share' / 'icons',
            Path.home() / '.icons',
            Path('/usr/local/share/icons'),
            Path('/usr/share/icons'),
        ]
        xdg_data_dirs = os.environ.get('XDG_DATA_DIRS', '')
        for d in xdg_data_dirs.split(':'):
            if d:
                candidates.append(Path(d) / 'icons')

        seen: set[Path] = set()
        dirs: list[Path] = []
        for path in candidates:
            if path not in seen and path.is_dir():
                seen.add(path)
                dirs.append(path)
        return dirs

    def _run_cmd(self, args: list[str]) -> str:
        try:
            res = subprocess.run(args, capture_output=True, text=True, timeout=1.0)
            if res.returncode == 0:
                return res.stdout.strip().strip("'\"")
        except (OSError, subprocess.SubprocessError):
            pass
        return ''

    def _detect_root_themes(self) -> list[str]:
        themes: list[str] = []

        def add_theme(name: str):
            name = name.strip().strip("'\"")
            if name and name not in themes:
                themes.append(name)

        desktop = (
            os.environ.get('XDG_CURRENT_DESKTOP', '')
            + ':'
            + os.environ.get('DESKTOP_SESSION', '')
        ).lower()

        if 'cinnamon' in desktop:
            add_theme(self._run_cmd(['gsettings', 'get', 'org.cinnamon.desktop.interface', 'icon-theme']))
        elif 'mate' in desktop:
            add_theme(self._run_cmd(['gsettings', 'get', 'org.mate.interface', 'icon-theme']))
        elif any(d in desktop for d in ('gnome', 'ubuntu', 'unity', 'budgie', 'pop')):
            add_theme(self._run_cmd(['gsettings', 'get', 'org.gnome.desktop.interface', 'icon-theme']))
        elif 'xfce' in desktop:
            add_theme(self._run_cmd(['xfconf-query', '-c', 'xsettings', '-p', '/Net/IconThemeName']))
            if not themes:
                xfce_xml = Path.home() / '.config' / 'xfce4' / 'xfconf' / 'xfce-perchannel-xml' / 'xsettings.xml'
                if xfce_xml.is_file():
                    try:
                        tree = ET.parse(xfce_xml)
                        for prop in tree.findall(".//property[@name='IconThemeName']"):
                            add_theme(prop.attrib.get('value', ''))
                    except (ET.ParseError, OSError):
                        pass
        elif 'kde' in desktop or 'plasma' in desktop:
            kdeglobals = Path.home() / '.config' / 'kdeglobals'
            if kdeglobals.is_file():
                parser = configparser.ConfigParser(interpolation=None)
                try:
                    parser.read(kdeglobals, encoding='utf-8')
                    add_theme(parser.get('Icons', 'Theme', fallback=''))
                except (configparser.Error, OSError):
                    pass

        if not themes:
            add_theme(self._run_cmd(['gsettings', 'get', 'org.gnome.desktop.interface', 'icon-theme']))

        if not themes:
            gtk_configs = (
                Path.home() / '.config' / 'gtk-4.0' / 'settings.ini',
                Path.home() / '.config' / 'gtk-3.0' / 'settings.ini',
                Path('/etc/gtk-3.0/settings.ini'),
            )
            parser = configparser.ConfigParser(interpolation=None)
            for cfg in gtk_configs:
                if cfg.is_file():
                    try:
                        parser.read(cfg, encoding='utf-8')
                        add_theme(parser.get('Settings', 'gtk-icon-theme-name', fallback=''))
                    except (configparser.Error, OSError):
                        pass

        if not themes:
            gtkrc2 = Path.home() / '.gtkrc-2.0'
            if gtkrc2.is_file():
                try:
                    content = gtkrc2.read_text(encoding='utf-8', errors='ignore')
                    match = re.search(r'gtk-icon-theme-name\s*=\s*["\']([^"\']+)["\']', content)
                    if match:
                        add_theme(match.group(1))
                except OSError:
                    pass

        if not themes:
            themes.append('Adwaita')
        return themes

    def _read_index_theme(self, theme: str) -> tuple[list[str], list[str], dict[str, tuple[int, int, bool, str]]]:
        """Return (inherits, directories, dir_meta) from a theme's index.theme."""
        if theme in self._index_cache:
            return self._index_cache[theme]

        inherits: list[str] = []
        directories: list[str] = []
        dir_meta: dict[str, tuple[int, int, bool, str]] = {}

        for base_dir in self._icon_dirs:
            index_file = base_dir / theme / 'index.theme'
            if not index_file.is_file():
                continue
            parser = configparser.ConfigParser(interpolation=None)
            try:
                parser.read(index_file, encoding='utf-8')
            except (configparser.Error, OSError):
                continue

            if not inherits:
                raw_inherits = parser.get('Icon Theme', 'Inherits', fallback='')
                inherits = [t.strip() for t in raw_inherits.split(',') if t.strip()]
            if not directories:
                raw_dirs = parser.get('Icon Theme', 'Directories', fallback='')
                directories = [d.strip() for d in raw_dirs.split(',') if d.strip()]
                for d in directories:
                    if parser.has_section(d):
                        try:
                            size = parser.getint(d, 'Size', fallback=0)
                        except ValueError:
                            size = 0
                        try:
                            scale = parser.getint(d, 'Scale', fallback=1)
                        except ValueError:
                            scale = 1
                        is_scalable = parser.get(d, 'Type', fallback='').lower() == 'scalable'
                        context = parser.get(d, 'Context', fallback='').strip().lower()
                        dir_meta[d] = (size, scale, is_scalable, context)

            if inherits or directories:
                break

        result = (inherits, directories, dir_meta)
        self._index_cache[theme] = result
        return result

    def _resolve_theme_chain(self, root_themes: list[str]) -> list[str]:
        """Resolve theme inheritance depth-first, always placing hicolor last."""
        chain: list[str] = []
        seen: set[str] = set()

        def visit(theme: str):
            if theme in seen or theme == 'hicolor':
                return
            seen.add(theme)
            chain.append(theme)
            inherits, _, _ = self._read_index_theme(theme)
            for parent in inherits:
                visit(parent)

        for root in root_themes:
            visit(root)

        chain.append('hicolor')
        return chain

    def _is_relevant_dir(self, rel: str, dir_meta: dict[str, tuple[int, int, bool, str]]) -> bool:
        rel_lower = rel.lower()
        if 'symbolic' in rel_lower:
            return False
        meta = dir_meta.get(rel)
        if meta and meta[3]:
            return meta[3] in RELEVANT_CONTEXTS
        return any(ctx in rel_lower for ctx in RELEVANT_CONTEXTS)

    def _dir_sort_key(self, rel: str, dir_meta: dict[str, tuple[int, int, bool, str]]) -> tuple[int, int, int]:
        size, scale, is_scalable, _ = dir_meta.get(rel, (0, 1, 'scalable' in rel.lower(), ''))
        effective_size = size * scale
        if effective_size == 0:
            return (0 if is_scalable else 1, 9999, scale)
        size_diff = abs(effective_size - self.icon_size)
        smaller_penalty = 1 if effective_size < self.icon_size else 0
        return (size_diff, smaller_penalty, scale)

    def _get_theme_icon_map(self, theme: str) -> dict[str, str]:
        """Build and cache {icon_name: best_icon_path} for places and mimetypes in a theme."""
        if theme in self._theme_maps:
            return self._theme_maps[theme]

        _, declared_dirs, dir_meta = self._read_index_theme(theme)
        relevant_dirs = [d for d in declared_dirs if self._is_relevant_dir(d, dir_meta)]
        ordered_rel_dirs = sorted(relevant_dirs, key=lambda d: self._dir_sort_key(d, dir_meta))

        icon_map: dict[str, str] = {}
        for base_dir in self._icon_dirs:
            theme_dir = base_dir / theme
            if not theme_dir.is_dir():
                continue

            if declared_dirs:
                candidate_dirs = [theme_dir / rel for rel in ordered_rel_dirs]
            else:
                candidate_dirs = [
                    p for p in theme_dir.rglob('*')
                    if p.is_dir() and self._is_relevant_dir(str(p.relative_to(theme_dir)), dir_meta)
                ]

            for subdir in candidate_dirs:
                if not subdir.is_dir():
                    continue
                try:
                    entries = sorted(
                        (
                            e for e in os.scandir(subdir)
                            if e.is_file() and os.path.splitext(e.name)[1].lower() in EXT_PRIORITY
                        ),
                        key=lambda e: EXT_PRIORITY[os.path.splitext(e.name)[1].lower()],
                    )
                except OSError:
                    continue
                for entry in entries:
                    stem = os.path.splitext(entry.name)[0]
                    icon_map.setdefault(stem, entry.path)

        self._theme_maps[theme] = icon_map
        return icon_map

    @lru_cache(maxsize=512)
    def _find_icon(self, icon_names: tuple[str, ...]) -> str | None:
        for name in icon_names:
            for theme in self._themes:
                icon_map = self._get_theme_icon_map(theme)
                if name in icon_map:
                    return icon_map[name]
        return None

    def get_icon(self, path: str) -> str:
        """Return the desktop theme icon path for `path`, or a default fallback."""
        if os.path.isdir(path):
            icon = self._find_icon(('folder', 'inode-directory'))
            return icon or DEFAULT_FOLDER_ICON

        mime_type, _ = mimetypes.guess_type(path)
        if mime_type:
            major, _, minor = mime_type.partition('/')
            candidates = (
                f'{major}-{minor}',
                f'{major}-x-generic',
                'application-octet-stream',
            )
            icon = self._find_icon(candidates)
            if icon:
                return icon

        return DEFAULT_FILE_ICON
