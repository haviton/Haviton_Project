"""Роз'єми станції. Тема й книга задаються в «Паспорті гри», а не тут."""

from .ai_model import AIModelConnector
from .compiler import CompilerConnector
from .generators import ElevenLabsConnector, MeshyConnector, OllamaConnector
from .godot import GodotConnector
from .free_libs import free_library_connectors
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
        *free_library_connectors(),
        GitConnector(),
        CompilerConnector(),
        MeshyConnector(),
        ElevenLabsConnector(),
        OllamaConnector(),
        *maker_connectors(),
    ]
