"""Запуск програми."""

import logging
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from omyn.core.world import Districts
from omyn.data import KYIV, first_scenario
from omyn.data.cities import Cities
from omyn.data.project import moved_to
from omyn.desktop import log
from omyn.desktop.page import register_scheme
from omyn.desktop.page_build import PageNotBuilt, build_if_needed
from omyn.desktop.window import TITLE, Window
from omyn.session import Session

logger = logging.getLogger(__name__)


def create_application() -> QApplication:
    register_scheme()
    application = QApplication(sys.argv[:1])
    application.setApplicationName(TITLE)
    return application


def program_folder() -> Path:
    """Тека, яку система дає програмі: журнал, міста, налаштування. Її назва залежить від назви QApplication."""
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def first_session(cities: Cities) -> Session:
    """Перша сцена, у Києві. Він іде разом із програмою, тому інтернет не потрібен."""
    kyiv = cities.find(KYIV.id)
    if kyiv is None:
        logger.warning("Карти Києва немає, летимо без районів")
        return Session(first_scenario())
    return Session(moved_to(kyiv.info.city, first_scenario()), Districts(kyiv.info.districts))


def main() -> int:
    log.configure()
    try:
        build_if_needed()
    except PageNotBuilt as error:
        logger.error("%s", error)
        return 1
    application = create_application()
    folder = program_folder()
    log.write_to_file(folder)
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl+C у терміналі закриває програму
    window = Window(first_session(Cities(folder / "cities")))
    window.show()
    return application.exec()
