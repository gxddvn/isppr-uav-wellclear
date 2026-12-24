"""Вікно програми складається зі справжніх частин: мережі, моделей, карти й панелей."""

from app.main import MainWindow
from tests import world  # noqa: F401  створює QApplication


def test_window_opens_without_arguments():
    window = MainWindow()
    assert window.scene3d.load_errors == []
    assert [o.name for o in window.scene3d.objects] == ["UAV #1", "Plane #1"]
    assert window.ml_system is window.scene3d.ml_system
