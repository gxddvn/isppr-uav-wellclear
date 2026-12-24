"""Логи програми: у термінал і в консоль головного вікна."""

import logging

from core import config

PROGRAM_LOGGERS = ("app", "core", "ml")  # чужі бібліотеки в консоль програми не пускаємо
TERMINAL_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
CONSOLE_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def configure() -> None:
    """Вмикає логи в термінал. Викликає точка входу, а не модулі."""
    logging.basicConfig(format=TERMINAL_FORMAT)
    for name in PROGRAM_LOGGERS:
        logging.getLogger(name).setLevel(config.LOG_LEVEL)


class ConsoleHandler(logging.Handler):
    """Показує логи в консолі вікна. show — функція, яка додає туди рядок."""

    def __init__(self, show):
        super().__init__()
        self.show = show
        self.setFormatter(logging.Formatter(CONSOLE_FORMAT, datefmt="%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        self.show(self.format(record))

    def attach(self) -> None:
        for name in PROGRAM_LOGGERS:
            logging.getLogger(name).addHandler(self)

    def detach(self) -> None:
        for name in PROGRAM_LOGGERS:
            logging.getLogger(name).removeHandler(self)
