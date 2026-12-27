"""Журнал: у термінал і у файл у теці програми, яку дає система."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from PySide6.QtCore import QStandardPaths

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
FILE_SIZE = 1_000_000  # байтів; старіше переходить в один запасний файл


def configure() -> None:
    logging.basicConfig(format=FORMAT)
    logging.getLogger("omyn").setLevel(logging.INFO)
    sys.excepthook = _unexpected


def write_to_file() -> Path:
    """Після створення QApplication: від його назви залежить тека."""
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / "omyn.log", maxBytes=FILE_SIZE, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter(FORMAT))
    logging.getLogger("omyn").addHandler(handler)
    return folder / "omyn.log"


def _unexpected(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, error, trace)
        return
    logging.getLogger("omyn").critical("Непередбачена помилка", exc_info=(kind, error, trace))
