"""Роз'єми станції. Тема й книга задаються в «Паспорті гри», а не тут."""

from .ai_model import AIModelConnector
from .godot import GodotConnector
from .library import FreesoundConnector, PolyHavenConnector
from .planned import planned_connectors
from .storage import StorageConnector
from .versions import GitConnector


def default_connectors():
    return [
        AIModelConnector(),
        GodotConnector(),
        StorageConnector(),
        PolyHavenConnector(),
        FreesoundConnector(),
        GitConnector(),
        *planned_connectors(),
    ]
