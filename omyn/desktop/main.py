"""Запуск програми."""

import logging
import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QLocale, QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from omyn.contract import OpenDemo
from omyn.core.world import Scenario
from omyn.data.cities import Cities
from omyn.data.demos import Demo
from omyn.data.settings import language_of
from omyn.desktop import log
from omyn.desktop.desk import Desk
from omyn.desktop.page import register_scheme
from omyn.desktop.page_build import PageNotBuilt, build_if_needed
from omyn.desktop.window import TITLE, Window
from omyn.session import Session

logger = logging.getLogger(__name__)

ICON = Path(__file__).parents[1] / "assets" / "icon.png"
CHROMIUM = "QTWEBENGINE_CHROMIUM_FLAGS"
# Немає відеокарти чи її драйвера — сцену малює процесор: повільно, але видно. Сам Chromium цього не робить, бо для
# чужих сторінок так небезпечно, а в нас лише своя
DRAW_WITHOUT_CARD = "--enable-unsafe-swiftshader"


def create_application() -> QApplication:
    os.environ[CHROMIUM] = f"{os.environ.get(CHROMIUM, '')} {DRAW_WITHOUT_CARD}".strip()
    register_scheme()
    application = QApplication(sys.argv[:1])
    application.setApplicationName(TITLE)
    if sys.platform != "darwin":  # на Mac значок бере сама система, з файлу програми
        application.setWindowIcon(QIcon(str(ICON)))
    return application


def program_folder() -> Path:
    """Тека, яку система дає програмі: журнал, міста, налаштування. Її назва залежить від назви QApplication."""
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    return folder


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
    cities = Cities(folder / "cities")
    language = language_of(QLocale.system().uiLanguages())
    desk = Desk(Session(Scenario()), cities, folder, language)
    desk.execute(OpenDemo(Demo.HEAD_ON))  # щоб перший екран не був порожній
    window = Window(desk)
    window.show()
    return application.exec()
