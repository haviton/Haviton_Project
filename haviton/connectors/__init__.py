"""Роз'єми першої версії станції. Тема й книга тепер задаються в «Паспорті гри»."""

from .ai_model import AIModelConnector
from .godot import GodotConnector
from .storage import StorageConnector


def default_connectors():
    return [
        AIModelConnector(),
        GodotConnector(),
        StorageConnector(),
    ]
