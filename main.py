import typing
from typing import Any

from ulauncher.api.client.Extension import Extension
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.shared.event import PreferencesEvent, PreferencesUpdateEvent, KeywordQueryEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.action.HideWindowAction import HideWindowAction

from engines.validation_engine import ValidationEngine
from engines.preferences_engine import PreferencesEngine, PreferenceValue, PreferencesListener
from engines.search_engine import SearchEngine

# To manxtain the structural rigidity, you must specify the preferences as specified in manifest.json
PreferencesEngine.init({
    "uplocate_norows": PreferenceValue(9, ValidationEngine.integer),
    "uplocate_nload": PreferenceValue(1000, ValidationEngine.integer)
})

class UPlocateExtension(Extension):
    def __init__(self):
        super().__init__()

        self.subscribe(PreferencesEvent, PreferencesListener())
        self.subscribe(PreferencesUpdateEvent, PreferencesListener())
        self.subscribe(KeywordQueryEvent, KeywordQueryEventListener())

class KeywordQueryEventListener(EventListener):
    def __init__(self):
        self.prefs = PreferencesEngine.get_instance()
        self.search_engine = SearchEngine()

    def on_event(self, event, extension):
        query = event.get_argument()

        # Show history
        if query is None:
            return RenderResultListAction([])

        search_results = self.search_engine.search(query)

        return RenderResultListAction([
            ExtensionResultItem(
                icon=r['icon'],
                name=r['title'],
                description=r['description'],
                on_enter=HideWindowAction()
            )
            for r in search_results
        ])

if __name__ == '__main__':
    UPlocateExtension().run()