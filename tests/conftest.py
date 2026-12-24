import os
import sys

import pytest

# Тести працюють без екрана: вікна створюються, але не показуються.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def close_windows():
    """Вікно не переживає свій тест: інакше його таймери й повідомлення спрацюють у чужому."""
    yield
    if sys.modules.get("PyQt6.QtWidgets"):  # тестам логіки PyQt не потрібен
        from PyQt6 import sip
        from PyQt6.QtWidgets import QApplication

        for widget in QApplication.topLevelWidgets():
            if not sip.isdeleted(widget):
                sip.delete(widget)
