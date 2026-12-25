"""Одна тема на все вікно: ніщо не лишається у кольорах системи, а назви читаються повністю."""

import re
import unicodedata

import pytest
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QHeaderView,
    QListWidget,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QSlider,
    QStatusBar,
    QTabBar,
    QTableWidget,
    QTabWidget,
    QTextEdit,
    QWidget,
)

from app import texts
from core.paths import ROOT
from tests.ui import open_window
from tests.world import plane, uav

KINDS = [
    QAbstractSpinBox,
    QComboBox,
    QHeaderView,
    QListWidget,
    QMenuBar,
    QPushButton,
    QSlider,
    QStatusBar,
    QTabBar,
    QTableWidget,
    QTextEdit,
]


def bright_part(widget: QWidget) -> float:
    """Яка частина віджета світла. На темній темі світлі лише літери."""
    image = widget.grab().toImage()
    points = [(x, y) for x in range(0, image.width(), 2) for y in range(0, image.height(), 2)]
    return sum(QColor(image.pixel(x, y)).lightness() > 140 for x, y in points) / len(points)


@pytest.fixture
def window(app_theme):
    """Без екрана Qt малює у світлих кольорах, тож усе, чого тема не чіпає, буде біле."""
    window = open_window([uav(), plane()])
    window.show()
    return window


def test_no_widget_is_left_out_of_the_theme(window):
    tabs = window.findChild(QTabWidget)
    seen = set()
    for tab in range(tabs.count()):
        tabs.setCurrentIndex(tab)
        QApplication.processEvents()
        for widget in window.findChildren(QWidget):
            kind = next((kind for kind in KINDS if isinstance(widget, kind)), None)
            if kind and widget.isVisible() and widget.width() > 1 and widget.height() > 1:
                seen.add(kind)
                assert bright_part(widget) < 0.35, f"{widget} світлий"
    assert seen == set(KINDS)


def test_menus_and_ready_made_windows_are_in_the_theme(window):
    box = QMessageBox(QMessageBox.Icon.NoIcon, "", texts.UNSAVED_QUESTION, QMessageBox.StandardButton.Save, window)
    window.sim_panel.control.showPopup()
    popup = window.sim_panel.control.view().window()
    for widget in (*window.menuBar().findChildren(QMenu), box, popup):
        widget.ensurePolished()
        widget.resize(widget.sizeHint().expandedTo(QSize(120, 60)))
        assert bright_part(widget) < 0.35, f"{widget} світлий"


def test_names_of_tabs_and_districts_are_not_cut(window):
    bar = window.findChild(QTabBar)
    for tab in range(bar.count()):
        assert bar.fontMetrics().horizontalAdvance(bar.tabText(tab)) < bar.tabRect(tab).width()
    assert bar.tabRect(bar.count() - 1).right() <= bar.width()
    table = window.district_heights_panel.table
    assert table.columnWidth(0) >= table.sizeHintForColumn(0)
    assert table.columnWidth(0) + table.columnWidth(1) <= table.viewport().width() + 1


def test_colors_live_only_in_the_theme_file():
    """Стиль, вписаний у код, тема змінити не може."""
    inline = []
    for path in (ROOT / "app").rglob("*.py"):
        code = path.read_text(encoding="utf-8")
        if path.name != "main.py":
            inline += re.findall(r"setStyleSheet|setPalette", code)
        inline += re.findall(r"[\"']#[0-9a-fA-F]{3,8}[\"';]", code)
    assert inline == []


def all_texts():
    for name, value in vars(texts).items():
        if name.isupper():
            yield from value.values() if isinstance(value, dict) else [value]


def test_buttons_have_words_and_no_emoji():
    """Емодзі кожна система малює по-своєму, а в тему вони не вписуються."""
    pictures = [text for text in all_texts() for sign in text if unicodedata.category(sign) == "So" and sign != "©"]
    assert pictures == []
