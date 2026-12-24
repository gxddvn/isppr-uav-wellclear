"""Що можна робити зі сценою під час польоту, а що — ні."""

import copy

import pytest
from PyQt6.QtCore import QEvent, QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

from app.main import MainWindow
from core.scenario import read_scenario
from tests import ui  # noqa: F401  створює QApplication
from tests.world import FixedModel, plane, uav

FAR = [uav(), plane(x=500, z=3000)]  # ніхто нікому не заважає


@pytest.fixture
def window(monkeypatch):
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda *args: None)
    window = MainWindow(ml_system=FixedModel())
    for mesh in window.scene3d.meshes.copy():
        window.scene3d.meshes[mesh] = None  # щоб підготувати 3D-модель, потрібна відеокарта
    window.scene3d.load_objects(copy.deepcopy(FAR))
    return window


def drag(scene, dx=100, dy=0, modifiers=Qt.KeyboardModifier.NoModifier):
    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    for kind, button, held, x, y in (
        (QEvent.Type.MouseButtonPress, left, left, 0, 0),
        (QEvent.Type.MouseMove, none, left, dx, dy),
        (QEvent.Type.MouseButtonRelease, left, none, dx, dy),
    ):
        QApplication.sendEvent(scene, QMouseEvent(kind, QPointF(x, y), QPointF(x, y), button, held, modifiers))


def type_speed_and_altitude(window):
    window.properties_panel.edit_speed.setText("77")
    window.properties_panel.edit_altitude.setText("99")
    window.properties_panel.btn_apply.click()
    window.properties_panel.edit_altitude.editingFinished.emit()


EDITS = {
    "додати БПЛА": lambda w: w.model_browser.btn_add_uav.click(),
    "додати літак": lambda w: w.model_browser.btn_add_plane.click(),
    "додати циліндр": lambda w: w.model_browser.btn_add_cylinder.click(),
    "додати сферу": lambda w: w.model_browser.btn_add_sphere.click(),
    "видалити": lambda w: w.model_browser.btn_delete.click(),
    "швидкість і висота": type_speed_and_altitude,
    "перетягнути": lambda w: drag(w.scene3d),
    "повернути": lambda w: drag(w.scene3d, modifiers=Qt.KeyboardModifier.ShiftModifier),
}


def scene_state(window):
    return copy.deepcopy([vars(o) for o in window.flight.objects])


@pytest.mark.parametrize("edit", EDITS)
def test_scene_is_edited_before_the_flight_and_after_it(window, edit):
    before = scene_state(window)
    window.sim_panel.btn_start.click()
    window.sim_panel.btn_stop.click()
    assert scene_state(window) == before
    EDITS[edit](window)
    assert scene_state(window) != before


@pytest.mark.parametrize("paused", [False, True])
@pytest.mark.parametrize("edit", EDITS)
def test_scene_is_locked_during_the_flight(window, edit, paused):
    window.sim_panel.btn_start.click()
    window.scene3d.update_simulation_step()
    if paused:
        window.sim_panel.btn_pause.click()
    before = scene_state(window)
    EDITS[edit](window)
    assert scene_state(window) == before
    assert not window.locked_hint.isHidden()  # пояснення, чому кнопки не працюють
    window.sim_panel.btn_stop.click()
    assert window.locked_hint.isHidden()


def test_district_heights_are_locked_during_the_flight(window):
    window.sim_panel.btn_start.click()
    heights = window.district_heights_panel
    assert not heights.table.cellWidget(0, 1).isEnabled()
    assert not heights.load_btn.isEnabled()
    window.sim_panel.btn_stop.click()
    assert heights.table.cellWidget(0, 1).isEnabled()


def test_models_can_be_looked_at_during_the_flight(window):
    window.sim_panel.btn_start.click()
    window.model_browser.list.setCurrentRow(1)
    assert window.scene3d.selected.name == "Plane #1"
    assert window.properties_panel.edit_speed.text() == "180.0"
    assert not window.model_browser.btn_delete.isEnabled()


def test_dragging_keeps_the_altitude(window):
    model = window.scene3d.selected
    drag(window.scene3d)
    assert model.position[1] == model.altitude == 50
    assert model.position[0] != 0


def test_stop_returns_to_the_place_where_the_model_was_dragged(window):
    model = window.scene3d.selected
    drag(window.scene3d)
    place = list(model.position)
    window.sim_panel.btn_start.click()
    window.scene3d.update_simulation_step()
    window.sim_panel.btn_stop.click()
    assert model.position == place


def test_typed_speed_is_used_even_without_apply(window):
    window.properties_panel.edit_speed.setText("77")
    window.sim_panel.btn_start.click()
    assert window.flight.uav.speed == 77


def test_second_start_does_not_restart_the_flight(window):
    window.sim_panel.btn_start.click()
    window.scene3d.update_simulation_step()
    before = scene_state(window)
    window.sim_panel.btn_start.click()
    assert scene_state(window) == before
    assert window.scene3d.is_simulating


# --- новий проєкт і шаблон ---
def answer(monkeypatch, window, button):
    """Відповідає на запитання й записує, чи летіли апарати, поки воно було на екрані."""
    flying = []

    def question(*args):
        flying.append(window.scene3d.timer.isActive())
        return button

    monkeypatch.setattr(QMessageBox, "question", question)
    return flying


def test_new_project_ends_the_flight(window, monkeypatch):
    flying = answer(monkeypatch, window, QMessageBox.StandardButton.Yes)
    window.sim_panel.btn_start.click()
    window.new_project()
    assert flying == [False]
    assert not window.scene3d.timer.isActive()
    assert not window.flight.in_progress
    assert window.flight.objects == []
    assert window.scene3d.selected is None
    assert window.properties_panel.current_model is None
    assert window.model_browser.btn_add_uav.isEnabled()


def test_refused_new_project_lets_the_flight_continue(window, monkeypatch):
    answer(monkeypatch, window, QMessageBox.StandardButton.No)
    window.sim_panel.btn_start.click()
    window.new_project()
    assert window.scene3d.timer.isActive()
    assert len(window.flight.objects) == 2


def test_refused_new_project_leaves_a_paused_flight_paused(window, monkeypatch):
    answer(monkeypatch, window, QMessageBox.StandardButton.No)
    window.sim_panel.btn_start.click()
    window.sim_panel.btn_pause.click()
    window.new_project()
    assert not window.scene3d.timer.isActive()
    assert window.flight.in_progress


def test_template_ends_the_flight(window):
    window.model_browser.list.setCurrentRow(1)
    window.sim_panel.btn_start.click()
    window.scene3d.update_simulation_step()
    window.templates_panel.load_selected_template(window.templates_panel.list.item(0))
    assert not window.scene3d.timer.isActive()
    assert not window.flight.in_progress
    assert window.scene3d.selected is window.flight.uav is window.properties_panel.current_model
    opened = scene_state(window)
    window.sim_panel.btn_stop.click()  # старий політ уже не повернеться
    assert scene_state(window) == opened


def test_template_saved_during_the_flight_has_the_starting_scene(window, monkeypatch, tmp_path):
    path = str(tmp_path / "scene.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (path, ""))
    before = window.flight.save()
    window.sim_panel.btn_start.click()
    for _ in range(20):
        window.scene3d.update_simulation_step()
    window.templates_panel.save_template()
    assert read_scenario(path)["objects"] == before
    assert window.scene3d.timer.isActive()  # вікно закрито, політ триває далі


def test_model_stays_locked_after_the_operator_cancelled_the_choice(window, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("", False))
    window.scene3d.load_objects([uav(), plane(z=400)])
    window.sim_panel.btn_start.click()
    window.scene3d.update_simulation_step()
    assert not window.scene3d.is_simulating
    assert not window.model_browser.btn_add_uav.isEnabled()
