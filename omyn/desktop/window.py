"""Вікно програми й зв'язок між сторінкою та потоком сесії."""

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow

from omyn.data.cities import Cities
from omyn.desktop.page import HOME, Page
from omyn.desktop.session_thread import SessionThread
from omyn.session import Session

TITLE = "Omyn"
SIZE = (1280, 800)  # точки екрана
SMALLEST = (960, 600)


class Program(QObject):
    """Програма, якою її бачить сторінка: send — сказати їй щось, message — почути."""

    message = Signal(str)
    _arrived = Signal(str)

    def __init__(self, session: Session, parent: QObject) -> None:
        super().__init__(parent)
        # Потік сесії лише кладе повідомлення в чергу вікна, далі їх передає сам потік вікна
        self._arrived.connect(self.message, Qt.ConnectionType.QueuedConnection)
        self._thread = SessionThread(session, deliver=self._arrived.emit)
        self._thread.start()

    @Slot(str)
    def send(self, text: str) -> None:
        self._thread.ask(text)

    def finish(self) -> None:
        self._thread.finish()


class Window(QMainWindow):
    def __init__(self, session: Session, cities: Cities) -> None:
        super().__init__()
        self.setWindowTitle(TITLE)
        self.resize(*SIZE)
        self.setMinimumSize(*SMALLEST)
        self.program = Program(session, self)
        self.view = QWebEngineView(self)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.page = Page(self.program, cities, self.view)
        self.view.setPage(self.page)
        self.setCentralWidget(self.view)
        self.view.load(HOME)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.program.finish()
        self.page.deleteLater()  # раніше за профіль, інакше Qt попереджає про неприємності
        super().closeEvent(event)
