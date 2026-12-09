"""Роз'єми першої версії станції."""

from .ai_model import AIModelConnector
from .godot import GodotConnector
from .storage import StorageConnector
from .game_input import GameInputConnector


def default_connectors():
    return [
        AIModelConnector(),
        GodotConnector(),
        GameInputConnector(),
        StorageConnector(),
    ]
