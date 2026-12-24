"""Вікно програми складається зі справжніх частин: мережі, моделей, карти й панелей."""

import logging

from PyQt6 import sip

from app.logs import configure
from app.main import MainWindow
from tests import world  # noqa: F401  створює QApplication


def test_window_opens_without_arguments():
    window = MainWindow()
    assert window.scene3d.load_errors == []
    assert [o.name for o in window.scene3d.objects] == ["UAV #1", "Plane #1"]
    assert window.ml_system is window.scene3d.ml_system


def test_console_shows_program_logs_and_hides_other_libraries():
    configure()
    window = MainWindow()
    logging.getLogger("core.risk_model").info("свій рядок")
    logging.getLogger("trimesh").warning("чужий рядок")
    text = window.console.text.toPlainText()
    assert "свій рядок" in text
    assert "чужий рядок" not in text


def test_closed_window_no_longer_receives_logs():
    configure()
    window = MainWindow()
    sip.delete(window)
    logging.getLogger("app").info("вікна вже немає")
