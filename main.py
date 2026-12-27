import os

from ulauncher.api.client.Extension import Extension
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.shared.event import PreferencesEvent, PreferencesUpdateEvent, KeywordQueryEvent, ItemEnterEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.action.ExtensionCustomAction import ExtensionCustomAction
from ulauncher.api.shared.action.OpenAction import OpenAction
from ulauncher.api.shared.action.CopyToClipboardAction import CopyToClipboardAction

from engines.validation_engine import ValidationEngine
from engines.preferences_engine import PreferencesEngine, PreferenceValue, PreferencesListener
from engines.search_engine import SearchEngine
from engines.history_engine import HistoryEngine

# To manxtain the structural rigidity, you must specify the preferences as specified in manifest.json
PreferencesEngine.init({
    "uplocate_norows": PreferenceValue(9, ValidationEngine.integer),
    "uplocate_nload": PreferenceValue(1000, ValidationEngine.integer)
})


def _get_norows(prefs: PreferencesEngine, default: int = 9) -> int:
    val = prefs.get_pref('uplocate_norows')
    if hasattr(val, 'value'):
        val = val.value
    try:
        return max(1, int(val))
    except (TypeError, ValueError):
        return default


def _build_result_items(results: list[dict]) -> list[ExtensionResultItem]:
    return [
        ExtensionResultItem(
            icon=r['icon'],
            name=r['title'],
            description=r['description'],
            on_enter=ExtensionCustomAction(
                {
                    'path': r['path'],
                    'is_dir': r['is_dir'],
                    'icon': r['icon'],
                },
                keep_app_open=True,
            ),
        )
        for r in results
    ]


class UPlocateExtension(Extension):
    def __init__(self):
        super().__init__()

        self.subscribe(PreferencesEvent, PreferencesListener())
        self.subscribe(PreferencesUpdateEvent, PreferencesListener())
        self.subscribe(KeywordQueryEvent, KeywordQueryEventListener())
        self.subscribe(ItemEnterEvent, ItemEnterEventListener())


class KeywordQueryEventListener(EventListener):
    def __init__(self):
        self.prefs = PreferencesEngine.get_instance()
        self.search_engine = SearchEngine()
        self.history_engine = HistoryEngine.get_instance()

    def on_event(self, event, extension):
        query = event.get_argument()

        # Show recently selected files and folders when no query is specified
        if query is None or not query.strip():
            recent = self.history_engine.get_recent(limit=_get_norows(self.prefs))
            return RenderResultListAction(_build_result_items(recent))

        search_results = self.search_engine.search(query)
        return RenderResultListAction(_build_result_items(search_results))


class ItemEnterEventListener(EventListener):
    def __init__(self):
        self.history_engine = HistoryEngine.get_instance()

    def on_event(self, event, extension):
        data = event.get_data() or {}
        path = data.get('path', '')
        is_dir = data.get('is_dir', False)
        icon = data.get('icon', 'images/file.png')

        if path:
            self.history_engine.add(path)

        explorer_target = path if is_dir else (os.path.dirname(path) or '/')
        items = [
            ExtensionResultItem(
                icon='images/folder.png',
                name='Open on file explorer',
                description=explorer_target,
                on_enter=OpenAction(explorer_target),
            ),
        ]

        if not is_dir:
            items.append(
                ExtensionResultItem(
                    icon=icon,
                    name='Open with default application',
                    description=path,
                    on_enter=OpenAction(path),
                )
            )

        items.append(
            ExtensionResultItem(
                icon='images/file.png',
                name='Copy path',
                description=path,
                on_enter=CopyToClipboardAction(path),
            )
        )

        return RenderResultListAction(items)


if __name__ == '__main__':
    UPlocateExtension().run()
