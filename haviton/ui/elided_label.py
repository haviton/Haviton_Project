"""Напис, що в тісному місці закінчується «…», а не обривається посеред слова. Повний текст — у підказці."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QLabel


class ElidedLabel(QLabel):
    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(text)
        self.setToolTip(text)

    def shown_text(self) -> str:
        fm, room = self.fontMetrics(), self.contentsRect().width()
        if fm.horizontalAdvance(self.text()) <= room:
            return self.text()
        cut = fm.elidedText(self.text(), Qt.ElideRight, room)
        return cut if len(cut) > 5 else ""            # «Гр…» нічого не каже — краще порожньо

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.contentsRect(), Qt.AlignVCenter | Qt.AlignLeft, self.shown_text())
