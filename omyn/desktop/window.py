"""Вікно програми й зв'язок між сторінкою та потоком сесії."""

import logging
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QObject, QStandardPaths, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QFileDialog, QMainWindow

from omyn.contract import Leaving, Outside, write_program
from omyn.data.project import ENDING
from omyn.desktop.about import address
from omyn.desktop.desk import Desk, NeedFile
from omyn.desktop.page import HOME, Page
from omyn.desktop.session_thread import Chosen, SessionThread

logger = logging.getLogger(__name__)

TITLE = "Omyn"
SIZE = (1280, 800)  # точки екрана
SMALLEST = (960, 600)
CRASHES_APART_S = 10.0  # падає частіше — відкривати сторінку знову немає сенсу


class Program(QObject):
    """Програма, якою її бачить сторінка: send — сказати їй щось, message — почути."""

    message = Signal(str)
    _arrived = Signal(str)
    _wanted = Signal(object)

    def __init__(self, desk: Desk, window: "Window") -> None:
        super().__init__(window)
        self.heard_from_page = False  # сторінка відкрилася й може показати питання
        # Потік сесії лише кладе повідомлення й прохання в чергу вікна, далі їх виконує сам потік вікна
        self._arrived.connect(self.message, Qt.ConnectionType.QueuedConnection)
        self._wanted.connect(lambda work: work(), Qt.ConnectionType.QueuedConnection)
        self._thread = SessionThread(
            desk,
            deliver=self._arrived.emit,
            choose_file=lambda need, chosen: self._wanted.emit(lambda: window.choose_file(need, chosen)),
            close_window=lambda: self._wanted.emit(window.leave),
            show_outside=lambda what: self._wanted.emit(lambda: window.show_outside(what)),
        )
        self._thread.start()

    @Slot(str)
    def send(self, text: str) -> None:
        self.heard_from_page = True
        self._thread.ask(text)

    def finish(self) -> None:
        self._thread.finish()


class Window(QMainWindow):
    def __init__(self, desk: Desk) -> None:
        super().__init__()
        self.setWindowTitle(TITLE)
        self.resize(*SIZE)
        self.setMinimumSize(*SMALLEST)
        self._desk = desk
        self._sure = False  # про незбережене вже спитали
        self._crashed = -CRASHES_APART_S  # коли сторінка впала востаннє
        self.program = Program(desk, self)
        self.view = QWebEngineView(self)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.page = Page(self.program, desk.cities, self.view)
        self.page.titleChanged.connect(self.setWindowTitle)  # назву проєкту складає сторінка
        self.page.renderProcessTerminated.connect(self._page_is_gone)
        self.view.setPage(self.page)
        self.setCentralWidget(self.view)
        self.view.load(HOME)

    def choose_file(self, need: NeedFile, chosen: Chosen) -> None:
        """Системне вікно «Відкрити» або «Зберегти». Доки воно відкрите, політ триває."""
        documents = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        suggested = documents / (need.suggested or f"omyn{ENDING}")  # повний шлях лишається, яким був
        dialog = QFileDialog(self)
        dialog.setDirectory(str(suggested.parent))
        dialog.setNameFilters([f"Omyn (*{ENDING})"] if need.saving else [f"Omyn (*{ENDING} *.json)"])
        if need.saving:
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            dialog.setDefaultSuffix(ENDING.removeprefix("."))
            dialog.selectFile(suggested.name)
        else:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.accepted.connect(lambda: chosen(Path(dialog.selectedFiles()[0])))
        dialog.rejected.connect(lambda: chosen(None))
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    def show_outside(self, what: Outside) -> None:
        if not QDesktopServices.openUrl(QUrl(address(what))):
            logger.warning("Система не відкрила %s", address(what))

    def leave(self) -> None:
        """Закрити, більше нічого не питаючи."""
        self._sure = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._desk.session.unsaved and not self._sure and self.program.heard_from_page:
            event.ignore()
            self.program.message.emit(write_program(Leaving()))
            return
        self.program.finish()
        self.page.deleteLater()  # раніше за профіль, інакше Qt попереджає про неприємності
        super().closeEvent(event)

    def _page_is_gone(self) -> None:
        """
        Сторінка впала. Сцена й політ живуть у Python, тож відкриваємо її знову. А доки вона мовчить, питати про
        незбережене нікому: інакше вікно не закрилося б ніколи.
        """
        logger.error("Сторінка впала")
        self.program.heard_from_page = False
        before, self._crashed = self._crashed, monotonic()
        if self._crashed - before > CRASHES_APART_S:
            self.view.load(HOME)
