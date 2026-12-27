import logging
import typing
from typing import Any, Callable
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.shared.event import PreferencesEvent, PreferencesUpdateEvent

logger = logging.getLogger(__name__)

class PreferencesListener(EventListener):
    """Listener that updates preferences automatically 
    """
    def __init__(self):
        self.prefs = PreferencesEngine.get_instance()

    def on_event(self, event, extension):
        if isinstance(event, PreferencesEvent):
            event_prefs = typing.cast(dict[str, Any], event.preferences)
            self.prefs.set_prefs(event_prefs)

        elif isinstance(event, PreferencesUpdateEvent):
            event_id = typing.cast(str, event.id)
            event_new_value = typing.cast(str, event.new_value)
            self.prefs.set_prefs({event_id: event_new_value})

class PreferencesEngine:
    """Singleton responsable for store and update settings file in real time
    """
    __instance : PreferencesEngine|None = None

    @staticmethod
    def init(prefs: dict[str, PreferenceValue]):
        """Creates the PreferencesEngine instance and specify the preferences structure

        Usage:
            # Use it after the import section on main.py to ensure its created before any code uses it
            PreferencesEngine.init({
                "uplocate_norows": PreferenceValue(9, ValidationEngine.integer),
                "uplocate_nload": PreferenceValue(1000, ValidationEngine.integer)
            })

        Args:
            prefs (dict[str, PreferenceValue]): Preferences Map, a dict with keys equal the ones specified on manifest.json
        """
        PreferencesEngine.__instance = PreferencesEngine(prefs)

    @staticmethod
    def get_instance() -> PreferencesEngine:
        if not isinstance(PreferencesEngine.__instance, PreferencesEngine):
            raise(Exception("Preferences Engine must be initiallized before use, use PreferencesEngine.init(...)"))
        return PreferencesEngine.__instance

    def __init__(self, prefs: dict[str, PreferenceValue]):
        self.__prefs = prefs

    def get_pref(self, key: str) -> Any:
        """Get preference value based on a key

        Args:
            key (str): key of the preference

        Returns:
            Any: value of the preference
        """
        return self.__prefs.get(key, None)

    def set_prefs(self, prefs: dict[str, Any]):
        """Update preferences values

        Args:
            prefs (dict[str, Any]): Id-Value pair of items to update
        """
        for k, v in prefs.items():
            if k in self.__prefs:
                self.__prefs[k] = v


class PreferenceValue[T]:
    def __init__(self, value: T, validation: Callable[[T], T]|None = None):
        self.value = value
        self.validation = validation

    def __get__(self) -> T:
        return self.value

    def __set__(self, value: T):
        self.value = value if self.validation is None else self.validation(value)