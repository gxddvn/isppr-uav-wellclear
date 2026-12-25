"""Вікно програми складається зі справжніх частин: моделей, карти й панелей."""

import logging
import math

import pytest
from PyQt6 import sip
from PyQt6.QtCore import QTranslator
from PyQt6.QtWidgets import QApplication, QMessageBox

from app import main as main_module
from app import texts
from app.logs import configure
from app.main import MainWindow
from core import config
from ml.ml_system import MLSystem
from tests.ui import open_window


def test_window_opens_without_arguments():
    window = MainWindow()
    assert window.scene3d.load_errors == []
    assert [o.name for o in window.scene3d.objects] == ["UAV #1", "Plane #1"]
    assert window.flight.network is None  # вимкнено: UW-FIX-034


def test_network_can_be_enabled(monkeypatch):
    monkeypatch.setattr(config, "NETWORK_ENABLED", True)
    window = MainWindow()
    assert window.load_errors == []
    window.sim_panel.btn_start.click()
    [step] = window.flight.step(lambda *_: None)
    assert isinstance(window.flight.network, MLSystem)
    assert not step.threats[0].unknown_to_network


def test_first_start_shows_a_flight_and_an_alarm():
    """Програму щойно відкрито: «Старт» без жодних налаштувань. Оператор одразу погоджується з порадою."""
    asked = []
    window = MainWindow()
    scene = window.scene3d
    uav, plane = scene.objects
    window.sim_panel.btn_start.click()
    assert scene.timer.isActive()  # жодних «Не всі моделі мають швидкість і висоту!»

    closest, alarm_at = math.inf, None
    for step in range(25 * 20):  # 25 секунд польоту
        scene.update_simulation_step()
        closest = min(closest, math.dist(uav.position, plane.position))
        for advice in window.flight.advice.values():
            asked.append(window.advice_panel.level.text())
            window.advice_panel.buttons[advice.options[0].maneuver].click()
        if asked and alarm_at is None:
            alarm_at = step / 20
    assert 1 < alarm_at < 5  # спершу видно політ, а довго чекати на тривогу не треба
    assert asked == ["Жовта зона: UAV #1"]
    assert closest > config.ZONE_RADIUS["yellow"]
    assert uav.mode == "route"  # обійшов і летить далі

    window.sim_panel.btn_stop.click()
    assert not window.project.changed


@pytest.mark.parametrize("content, reason", [(None, "немає файлу"), ("не JSON {", texts.FILE_NOT_JSON)])
def test_program_opens_without_the_demo(monkeypatch, tmp_path, messages, content, reason):
    demo = tmp_path / "Demo.json"
    if content:
        demo.write_text(content, encoding="utf-8")
    monkeypatch.setattr(main_module, "DEMO_PATH", demo)
    window = MainWindow()
    assert window.scene3d.objects == []
    QApplication.processEvents()
    [message] = messages
    assert message.startswith("Не вдалося відкрити демо-сценарій")
    assert reason in message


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


def test_ready_made_windows_speak_ukrainian(app_theme):
    """Кнопки в них малює сам Qt, тому texts.py на них не впливає."""
    box, buttons = QMessageBox(), QMessageBox.StandardButton
    box.setStandardButtons(buttons.Save | buttons.Discard | buttons.Cancel)
    titles = [box.button(kind).text() for kind in (buttons.Save, buttons.Discard, buttons.Cancel)]
    assert titles[0] == "Зберегти"
    assert titles[1] in ("Не зберігати", "Відхилити")  # перше — на Mac, друге — на решті систем
    assert titles[2] == "Скасувати"


def test_program_works_without_the_translation(app_theme, monkeypatch, caplog):
    monkeypatch.setattr(QTranslator, "load", lambda *args: False)
    main_module.prepare_app(app_theme)
    assert "Немає українського перекладу Qt" in caplog.text


def test_scene_gets_the_most_space():
    """Монітор із малюнком — головне у вікні: ширшає вікно, а росте лише сцена."""
    window = open_window()
    window.show()
    widths = []
    for width in (1400, 1900):
        window.resize(width, 900)
        QApplication.processEvents()
        widths.append((window.scene3d.width(), window.advice_panel.width(), window.sim_panel.width()))
    (scene, *panels), (wide_scene, *wide_panels) = widths
    assert scene > sum(panels) * 1.5
    assert wide_scene == scene + 500
    assert wide_panels == panels
