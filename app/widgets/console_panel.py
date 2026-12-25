from PyQt6.QtWidgets import QLabel, QTextEdit, QVBoxLayout, QWidget

from app import texts
from core import config


class ConsolePanel(QWidget):
    """Нижня консоль для логів."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.addWidget(QLabel(texts.CONSOLE))
        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.text.document().setMaximumBlockCount(config.CONSOLE_LINES)
        layout.addWidget(self.text)

    def log(self, message: str):
        self.text.append(message)
