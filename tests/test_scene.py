"""Сцена передає дії оператора в політ і показує, що з ним відбувається."""

import pytest
from PyQt6.QtWidgets import QInputDialog

from app import texts
from app.widgets.model_browser import ModelBrowser
from core.objects import CLASSES
from tests.ui import open_scene
from tests.world import plane, uav

YELLOW = [uav(), plane(z=400)]  # летять назустріч: до зіткнення ще 5 секунд


@pytest.fixture
def answer(monkeypatch):
    """Оператор обирає перший варіант, у якому є потрібне слово; None — закриває вікно."""

    def set_answer(word):
        def get_item(parent, title, label, options, *args):
            return next((o for o in options if word and word in o), ""), word is not None

        monkeypatch.setattr(QInputDialog, "getItem", get_item)

    return set_answer


def test_operator_choice_reaches_the_flight(answer):
    answer("Вправо")
    scene = open_scene(YELLOW)
    scene.start_simulation()
    scene.update_simulation_step()
    assert scene.is_simulating
    assert scene.flight.uav.maneuver_in_progress
    assert scene.flight.uav.course == -90  # на схід: на сцені він праворуч


def test_cancelled_choice_leaves_simulation_paused(answer):
    answer(None)
    scene = open_scene(YELLOW)
    scene.start_simulation()
    scene.update_simulation_step()
    assert not scene.is_simulating
    assert not scene.flight.uav.maneuver_in_progress


def test_slider_changes_only_how_often_steps_are_made():
    scene = open_scene([uav()])
    scene.set_speed_factor(0.2)
    assert not scene.is_simulating  # повзунок сам нічого не запускає
    scene.start_simulation()
    assert scene.timer.interval() == 250  # 4 кроки на секунду замість 20
    scene.set_speed_factor(2.0)
    assert scene.timer.interval() == 25
    before = scene.flight.uav.position[2]
    scene.update_simulation_step()
    assert scene.flight.uav.position[2] - before == pytest.approx(120 / 3.6 * 0.05)


def test_simulation_without_uav_pauses():
    scene = open_scene([uav()])
    scene.start_simulation()
    scene.objects.clear()
    scene.update_simulation_step()
    assert not scene.is_simulating


def test_second_uav_can_be_added_from_the_panel():
    scene = open_scene([uav()])
    browser = ModelBrowser(scene)
    browser.btn_add_uav.click()
    assert [o.name for o in scene.flight.uavs] == ["UAV #1", "UAV #2"]
    browser.btn_add_uav.click()
    assert browser.list.count() == 3


def test_every_kind_can_be_added_and_gets_unique_name():
    scene = open_scene()
    names = [scene.add_model(kind).name for kind in [*CLASSES, *CLASSES]]
    assert names[:4] == ["UAV #1", "Plane #1", "Cylinder #1", "Sphere #1"]
    assert names[4:] == ["UAV #2", "Plane #2", "Cylinder #2", "Sphere #2"]


def test_every_maneuver_and_start_problem_has_a_text():
    from core.flight import Reason
    from core.maneuvers import Maneuver

    assert set(texts.MANEUVERS) == set(Maneuver)
    assert set(texts.START_PROBLEMS) == set(Reason)
