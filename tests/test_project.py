"""Меню «Файл»: відкрити й зберегти проєкт, не втратити незбережене."""

import json
import os

import pytest
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from app import texts
from tests.ui import contents, full_scene, open_window, type_in
from tests.world import plane, uav

Button = QMessageBox.StandardButton


@pytest.fixture
def window():
    return open_window([uav(), plane(x=500, z=3000)])


@pytest.fixture
def answers(monkeypatch):
    """Відповіді на питання про незбережені зміни. Зайве питання — помилка: відповіді на нього немає."""
    answers = []
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answers.pop(0))
    return answers


def menu(window, text):
    [action] = [a for m in window.menuBar().actions() for a in m.menu().actions() if a.text() == text]
    action.trigger()


REPLACEMENTS = {
    "новий проєкт": lambda w: menu(w, texts.MENU_NEW_PROJECT),
    "відкрити проєкт": lambda w: menu(w, texts.MENU_OPEN_PROJECT),
    "шаблон зі списку": lambda w: w.templates_panel.load_selected_template(w.templates_panel.list.item(0)),
    "шаблон з файлу": lambda w: w.templates_panel.load_template_dialog(),
    "вихід": lambda w: menu(w, texts.MENU_EXIT),
}

CHANGES = {
    "додати": lambda w: w.model_browser.btn_add_sphere.click(),
    "видалити": lambda w: w.model_browser.btn_delete.click(),
    "висота району": lambda w: w.district_heights_panel.table.cellWidget(0, 1).setValue(77),
    "хто маневрує": lambda w: w.sim_panel.control.setCurrentIndex(1),
    "введено, але не застосовано": lambda w: type_in(w.properties_panel.edit_speed, "77"),
}


def test_saved_project_opens_the_same(path, answers, messages):
    """Зберегти, закрити програму, відкрити — сценарій той самий."""
    window = full_scene()
    window.model_browser.btn_add_plane.click()
    menu(window, texts.MENU_SAVE_PROJECT)
    assert window.close()  # без питань: усе збережено

    opened = open_window([uav()])
    menu(opened, texts.MENU_OPEN_PROJECT)
    assert contents(opened) == contents(window)
    assert opened.district_heights_panel.table.cellWidget(2, 1).value() == 41
    assert opened.sim_panel.speed_slider.value() == 8
    assert messages == []


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("replace", REPLACEMENTS)
def test_unsaved_changes_are_not_lost(window, answers, messages, path, replace, change):
    window.show()
    CHANGES[change](window)
    before = contents(window)
    answers.append(Button.Cancel)
    REPLACEMENTS[replace](window)
    assert answers == []
    assert contents(window)[0][1:] == before[0][1:]
    assert window.project.changed
    assert window.isVisible()


@pytest.mark.parametrize("replace", ["новий проєкт", "вихід"])
def test_changes_are_saved_when_asked(window, answers, path, replace):
    window.show()
    window.model_browser.btn_add_sphere.click()
    answers.append(Button.Save)
    REPLACEMENTS[replace](window)
    with open(path, encoding="utf-8") as f:
        assert [o["id"] for o in json.load(f)["objects"]] == ["UAV #1", "Plane #1", "Sphere #1"]
    assert window.flight.objects == [] or not window.isVisible()


def test_cancelled_save_keeps_the_window_open(window, answers, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: ("", ""))
    window.show()
    window.model_browser.btn_add_sphere.click()
    answers.append(Button.Save)
    assert not window.close()
    assert len(window.flight.objects) == 3


def test_failed_save_keeps_the_window_open(window, answers, messages, monkeypatch, tmp_path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(tmp_path / "немає" / "p.json"), ""))
    window.show()
    window.model_browser.btn_add_sphere.click()
    answers.append(Button.Save)
    assert not window.close()
    assert messages[0].startswith("Не вдалося зберегти проєкт")
    assert window.project.changed


def test_discarded_changes_do_not_stop_the_exit(window, answers):
    window.show()
    window.model_browser.btn_add_sphere.click()
    answers.append(Button.Discard)
    assert window.close()


@pytest.mark.parametrize("replace", REPLACEMENTS)
def test_nothing_is_asked_when_nothing_changed(window, answers, messages, monkeypatch, replace):
    """Політ, вибір моделі й швидкість програвання — не зміни."""
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: ("", ""))
    window.model_browser.list.setCurrentRow(1)
    window.sim_panel.speed_slider.setValue(9)
    window.sim_panel.btn_start.click()
    for _ in range(20):
        window.scene3d.update_simulation_step()
    REPLACEMENTS[replace](window)  # запитання зламало б тест: відповіді немає
    assert not window.project.changed


@pytest.mark.parametrize("content", ["це не JSON {", '{"objects": [{"type": "UAV"}]}'])
def test_broken_project_changes_nothing(answers, messages, path, content):
    window = full_scene()
    before = contents(window)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    window.sim_panel.btn_start.click()
    menu(window, texts.MENU_OPEN_PROJECT)
    [message] = messages
    assert message.startswith("Не вдалося відкрити проєкт")
    assert contents(window) == before
    assert window.scene3d.timer.isActive()


def test_exit_ends_the_flight(window, answers):
    window.show()
    window.sim_panel.btn_start.click()
    assert window.close()
    assert not window.scene3d.timer.isActive()


def test_save_proposes_the_file_of_the_project(window, answers, messages, path, monkeypatch):
    proposed = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (proposed.append(args[2]), (path, ""))[1])
    menu(window, texts.MENU_SAVE_PROJECT)
    menu(window, texts.MENU_SAVE_PROJECT)
    menu(window, texts.MENU_OPEN_PROJECT)
    menu(window, texts.MENU_SAVE_PROJECT)
    REPLACEMENTS["шаблон зі списку"](window)  # це вже не той проєкт, його файл не затираємо
    menu(window, texts.MENU_SAVE_PROJECT)
    assert proposed == [texts.PROJECT_FILE, path, path, texts.PROJECT_FILE]
    assert os.path.exists(path)
