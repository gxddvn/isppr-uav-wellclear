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
                if hasattr(widget, "flight"):  # головне вікно; без цього карти сотні вікон займають понад 4 ГБ
                    widget.flight.kyiv_map.image = None
                sip.delete(widget)


@pytest.fixture(autouse=True)
def no_unexpected_questions(monkeypatch):
    """Справжнє вікно з питанням чекало б на відповідь вічно, тому несподіване питання — помилка тесту."""

    def question(*args):
        raise AssertionError(f"програма спитала: {args[2]}")

    if sys.modules.get("PyQt6.QtWidgets"):
        from PyQt6.QtWidgets import QMessageBox

        monkeypatch.setattr(QMessageBox, "question", question)


@pytest.fixture
def app_theme():
    """Тема й переклад, з якими програма стартує. Решті тестів вони не потрібні й лише сповільнили б їх."""
    from PyQt6.QtCore import QTranslator
    from PyQt6.QtWidgets import QApplication

    from app.main import prepare_app

    app = QApplication.instance() or QApplication([])
    style = app.style().name()
    prepare_app(app)
    yield app
    app.setStyleSheet("")
    app.setStyle(style)
    app.styleHints().unsetColorScheme()
    for translator in app.findChildren(QTranslator):
        app.removeTranslator(translator)
        translator.setParent(None)


@pytest.fixture
def messages(monkeypatch):
    """Тексти вікон із повідомленнями замість самих вікон."""
    from PyQt6.QtWidgets import QMessageBox

    shown = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda parent, title, text, *args: shown.append(text))
    return shown


@pytest.fixture
def path(monkeypatch, tmp_path):
    """Файл, який користувач вибирає і щоб зберегти, і щоб відкрити."""
    from PyQt6.QtWidgets import QFileDialog

    path = str(tmp_path / "scene.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (path, ""))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (path, ""))
    return path
