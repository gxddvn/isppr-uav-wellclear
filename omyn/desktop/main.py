"""Запуск програми."""

import logging
import signal
import sys

from PySide6.QtWidgets import QApplication

from omyn.data import first_scenario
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


def main() -> int:
    log.configure()
    try:
        build_if_needed()
    except PageNotBuilt as error:
        logger.error("%s", error)
        return 1
    application = create_application()
    log.write_to_file()
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl+C у терміналі закриває програму
    window = Window(Session(first_scenario()))
    window.show()
    return application.exec()
