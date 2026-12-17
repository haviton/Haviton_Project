"""Програвач звуку прямо у вікні: файл з диска чи посилання бібліотеки. Без QtMultimedia — відкриває в системі."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

try:                                   # QtMultimedia є в повному PySide6; якщо немає — запасний шлях
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
except Exception:  # noqa: BLE001
    QAudioOutput = QMediaPlayer = None


class Player:
    """Один програвач на вікно: play(джерело) — грає, повторне натискання тієї самої кнопки — стоп."""

    def __init__(self, parent=None):
        self.current = ""
        self.player = None
        if QMediaPlayer is not None:
            try:
                self.player = QMediaPlayer(parent)
                self.output = QAudioOutput(parent)
                self.output.setVolume(0.8)
                self.player.setAudioOutput(self.output)
            except Exception:  # noqa: BLE001
                self.player = None

    @property
    def inside(self) -> bool:
        """Чи грає у вікні (True) чи відкриватиме системним програвачем / браузером."""
        return self.player is not None

    def toggle(self, source: str) -> bool:
        """Грає джерело (шлях чи URL); якщо воно вже грає — зупиняє. Повертає True, якщо тепер грає."""
        if not source:
            return False
        url = QUrl(source) if source.startswith(("http://", "https://")) else QUrl.fromLocalFile(str(Path(source)))
        if self.player is None:
            QDesktopServices.openUrl(url)
            return False
        if self.current == source and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.stop()
            return False
        self.current = source
        self.player.setSource(url)
        self.player.play()
        return True

    def stop(self) -> None:
        if self.player is not None:
            self.player.stop()
