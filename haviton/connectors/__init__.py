"""Роз'єми станції. Тема й книга задаються в «Паспорті гри», а не тут."""

from .ai_model import AIModelConnector
from .compiler import CompilerConnector
from .generators import ElevenLabsConnector, MeshyConnector, OllamaConnector
from .godot import GodotConnector
from .library import FreesoundConnector, PolyHavenConnector
from .makers import maker_connectors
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
        CompilerConnector(),
        MeshyConnector(),
        ElevenLabsConnector(),
        OllamaConnector(),
        *maker_connectors(),
    ]
