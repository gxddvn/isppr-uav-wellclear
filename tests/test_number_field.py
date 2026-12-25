"""Поля для чисел: кома й крапка рівноцінні, недопустиме видно одразу, а на екрані завжди те, що на сцені."""

import copy
import json
from pathlib import Path

import pytest
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from core import config
from tests.ui import open_window, type_in
from tests.world import plane, uav

ENTER = Qt.Key.Key_Return


@pytest.fixture
def window():
    return open_window([uav(speed=120), plane(z=5000)])


def field_and_label(window, name):
    """Поле, напис про помилку поруч із ним і спосіб прочитати число зі сцени."""
    if name == "район":
        panel, district = window.district_heights_panel, window.flight.kyiv_map.districts[0]
        return panel.table.cellWidget(0, 1), panel.problem, lambda: district.min_altitude
    panel, attribute = window.properties_panel, {"швидкість": "speed", "висота": "altitude"}[name]
    return panel.fields[attribute], panel.problems[attribute], lambda: getattr(window.flight.uav, attribute)


FIELDS = pytest.mark.parametrize("name", ["швидкість", "висота", "район"])


@FIELDS
@pytest.mark.parametrize("typed", ["112,5", "112.5", " 112,50 "])
def test_comma_and_dot_are_the_same(window, name, typed):
    field, problem, on_scene = field_and_label(window, name)
    type_in(field, typed)
    assert problem.isHidden()
    QTest.keyClick(field, ENTER)
    assert on_scene() == 112.5
    assert field.text() == "112,5"
    assert window.project.changed


@FIELDS
@pytest.mark.parametrize("typed", ["", "-5", "12x", "сто", "1,2,3", "nan", "inf", "99999"])
def test_wrong_number_is_seen_at_once(window, name, typed):
    field, problem, on_scene = field_and_label(window, name)
    before = on_scene()
    type_in(field, "7")
    type_in(field, typed)
    if not typed:
        QTest.keyClick(field, Qt.Key.Key_Backspace)
    assert not problem.isHidden()
    assert "Потрібне число від 0 до" in problem.text()
    assert field.property("wrong") is True

    QTest.keyClick(field, ENTER)  # поле показує те, що на сцені, а напис пояснює, чому не введене
    assert on_scene() == before
    assert float(field.text()) == before
    assert problem.text().endswith(f"Лишилося {before:.0f}.")
    assert field.property("wrong") is False

    type_in(field, "80")
    assert problem.isHidden()
    QTest.keyClick(field, ENTER)
    assert on_scene() == 80


@FIELDS
def test_wrong_number_left_in_the_field_does_not_reach_the_flight(window, name):
    """Enter не натиснуто, одразу «Старт»."""
    field, problem, on_scene = field_and_label(window, name)
    before = on_scene()
    type_in(field, "99999")
    window.sim_panel.btn_start.click()
    assert on_scene() == before
    assert float(field.text()) == before
    assert problem.text().endswith(f"Лишилося {before:.0f}.")


def test_message_names_the_limits_and_the_district(window):
    panel, heights = window.properties_panel, window.district_heights_panel
    type_in(panel.edit_speed, "x")
    assert panel.problems["speed"].text() == "Потрібне число від 0 до 2000 км/год."
    assert panel.problems["altitude"].isHidden()
    type_in(heights.table.cellWidget(0, 1), "x")
    district = window.flight.kyiv_map.districts[0].name
    assert heights.problem.text() == f"{district}: Потрібне число від 0 до 5000 м."


def test_wrong_number_is_red(app_theme, window):
    field = window.properties_panel.edit_speed
    window.show()
    colors = []
    for typed in ("50", "50x", "50"):
        type_in(field, typed)
        colors.append(field.palette().text().color().name())
    assert colors[1] == "#ff8a80"
    assert colors[0] == colors[2] != colors[1]


def test_every_number_has_its_unit(window):
    form, table = window.properties_panel.form, window.district_heights_panel.table
    fields = window.properties_panel.fields
    assert form.labelForField(fields["speed"]).text() == "Швидкість, км/год:"
    assert form.labelForField(fields["altitude"]).text() == "Висота, м:"
    assert table.horizontalHeaderItem(1).text() == "Мінімальна висота, м"


def test_fractional_height_of_a_district_survives(window, path):
    """Раніше поле було лише для цілих: 32,5 з файлу показувало як 32."""
    type_in(window.district_heights_panel.table.cellWidget(0, 1), "32,5")
    window.save_project()  # з поля ще не вийшли
    opened = open_window()
    opened.open_project()
    assert opened.flight.kyiv_map.districts[0].min_altitude == 32.5
    assert opened.district_heights_panel.table.cellWidget(0, 1).text() == "32,5"


@pytest.mark.parametrize("button", ["старт", "шаблон", "експорт"])
def test_typed_number_counts_even_without_enter(window, path, messages, button):
    """На Mac кнопка не забирає фокус, тож з поля ніхто не вийшов."""
    type_in(window.district_heights_panel.table.cellWidget(0, 1), "44")
    type_in(window.properties_panel.edit_speed, "95")
    buttons = {
        "старт": window.sim_panel.btn_start,
        "шаблон": window.templates_panel.btn_save,
        "експорт": window.district_heights_panel.save_btn,
    }
    buttons[button].click()
    assert window.flight.kyiv_map.districts[0].min_altitude == 44
    if button == "старт":
        assert window.flight.uav.speed == 95
        return
    saved = json.loads(Path(path).read_text(encoding="utf-8"))
    if button == "шаблон":
        assert saved["objects"][0]["speed"] == 95
        saved = saved["min_altitudes"]
    assert saved[window.flight.kyiv_map.districts[0].name] == 44


@pytest.mark.parametrize("value, shown", [(61.23456, "61,23"), (12_345.0, "12345"), (-3.0, "-3")])
def test_looking_does_not_change_the_number(window, value, shown):
    """Округлене чи завелике для поля число з файлу лишається у моделі таким, як було."""
    model = window.flight.uav
    model.altitude = value
    panel = window.properties_panel
    panel.set_model(model)
    assert panel.edit_altitude.text() == shown
    panel.apply_changes()
    panel.set_model(None)
    assert model.altitude == value
    assert panel.problems["altitude"].isHidden()


def test_typed_number_belongs_to_the_model_it_was_typed_for(window):
    before = copy.deepcopy(vars(window.flight.objects[1]))
    type_in(window.properties_panel.edit_speed, "95")
    window.model_browser.list.setCurrentRow(1)
    assert window.flight.uav.speed == 95
    assert vars(window.flight.objects[1]) == before


def test_empty_fields_when_nothing_is_selected(window):
    panel = window.properties_panel
    window.model_browser.select(None)
    assert [field.text() for field in panel.fields.values()] == ["", ""]
    panel.apply_changes()
    assert all(label.isHidden() for label in panel.problems.values())


def test_scrolling_the_table_does_not_change_the_heights(window):
    """Поля в таблиці під курсором ловили коліщатко, і висоти мінялися самі."""
    field = window.district_heights_panel.table.cellWidget(0, 1)
    before = field.value()
    nothing, pos = QPoint(0, 0), QPointF(5, 5)
    buttons, keys = Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
    QApplication.sendEvent(
        field, QWheelEvent(pos, pos, nothing, QPoint(0, -360), buttons, keys, Qt.ScrollPhase.NoScrollPhase, False)
    )
    assert field.value() == before


def test_limits_leave_room_above_every_district():
    assert config.HIGHEST_ALTITUDE > config.HIGHEST_DISTRICT + config.MIN_ALTITUDE_MARGIN
