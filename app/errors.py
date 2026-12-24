"""Помилки словами для користувача: зламані файли й усе, чого програма не передбачила."""

import json
import logging
import sys
import traceback

from PyQt6.QtCore import QThread, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from app import texts

logger = logging.getLogger(__name__)

# Так закінчується читання файлу, якого немає або вміст якого не той, на який чекає програма.
FILE_ERRORS = (OSError, ValueError, LookupError, TypeError, AttributeError)

_shown: set[tuple[str, int]] = set()  # місця в коді, про помилку в яких користувач уже знає


def explain(error: Exception) -> str:
    """Чому файл не прочитано, без термінів з коду."""
    if isinstance(error, FileNotFoundError):
        return texts.FILE_MISSING.format(path=error.filename or error)
    if isinstance(error, OSError):
        return texts.FILE_NOT_READ.format(error=error)
    if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError)):
        return texts.FILE_NOT_JSON
    if isinstance(error, KeyError):
        return texts.FIELD_MISSING.format(field=error.args[0])
    return texts.FILE_BROKEN


def describe(text: str, error: Exception) -> str:
    """Готове повідомлення: text із поясненням на місці {error}. Точна помилка йде в лог."""
    message = text.format(error=explain(error))
    logger.error("%s [%r]", message, error)
    return message


def install_excepthook() -> None:
    """Без цього необроблена помилка в обробнику Qt завершує весь процес."""
    sys.excepthook = on_unexpected_error


def on_unexpected_error(error_type, error, trace) -> None:
    if issubclass(error_type, KeyboardInterrupt):
        sys.__excepthook__(error_type, error, trace)
        return
    logger.critical("Непередбачена помилка", exc_info=(error_type, error, trace))

    # Помилка в кроці симуляції чи малюванні повторюється десятки разів на секунду: вікно відкриваємо раз.
    frames = traceback.extract_tb(trace)
    place = (frames[-1].filename, frames[-1].lineno or 0) if frames else ("", 0)
    if QApplication.instance() is None or place in _shown:
        return
    _shown.add(place)

    def show():
        text = texts.UNEXPECTED_ERROR.format(error=f"{error_type.__name__}: {error}")
        QMessageBox.critical(QApplication.activeWindow(), texts.ERROR, text)

    thread = QThread.currentThread()
    if thread is not None and thread.loopLevel() > 0:
        QTimer.singleShot(0, show)  # не посеред малювання, а після нього
    else:
        show()
