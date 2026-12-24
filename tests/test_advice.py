"""Хто маневрує, коли є загроза: програма лише радить або, якщо оператор мовчить, діє сама."""

import json
import re

import pytest

from app import texts
from core import config
from core.flight import Control
from core.maneuvers import Maneuver
from tests.golden import load_scenarios, objects_of
from tests.ui import open_window
from tests.world import MANEUVERS, World, plane, uav

YELLOW = [uav(), plane(z=450)]  # летять назустріч, тривога одразу: до зіткнення 5 секунд
RED = [uav(), plane(z=150)]  # менше двох
ASIDE = [uav(), plane(x=70, z=800)]  # розминуться за 70 м: зона весь час жовта


def fly(world, seconds, operator=None):
    """Рішення разом із часом, секунди від старту."""
    world.start()
    decisions = []
    for step in range(round(seconds / config.STEP_S)):
        decisions += [(round(step * config.STEP_S, 2), decision) for decision in world.step(operator)]
    return decisions


# --- «Лише радить» ---
@pytest.mark.parametrize("objects", [YELLOW, RED, *map(objects_of, load_scenarios().values())])
def test_program_that_only_advises_never_maneuvers(objects):
    world = World(objects)
    assert fly(world, 15) == []
    assert world.uav.mode == "route"
    assert (world.uav.turn, world.uav.altitude) == (0, 50)


def test_operator_is_asked_in_the_red_zone_too():
    world = World(RED)
    assert world.risk() >= config.DANGER_RISK
    assert fly(world, 0.05, "Вліво") == [(0, "оператор: Вліво")]


def test_operator_is_asked_again_when_the_maneuver_did_not_help():
    """Спуск від літака, який і сам на цій висоті: загроза росте до найвищої, тож вибір можна змінити."""
    decisions = fly(World(objects_of(load_scenarios()["uav_scenario_1"])), 3, "Підйом")
    assert len(decisions) > 1
    again = [second for second, _ in decisions]
    assert min(b - a for a, b in zip(again[1:], again[2:], strict=False)) >= config.MANEUVER_HOLD_S


def test_advice_follows_the_situation_while_the_operator_thinks():
    world = World(YELLOW)
    fly(world, 0.05)
    first = world.flight.advice["UAV #1"].options
    for _ in range(round(1 / config.STEP_S)):
        world.step(None)
    later = world.flight.advice["UAV #1"].options
    assert later[0].closest < first[0].closest  # що довше чекати, то ближче розійдуться


# --- «Маневрує сама» ---
@pytest.mark.parametrize("objects, wait", [(ASIDE, config.ANSWER_S), (RED, config.ANSWER_IN_DANGER_S)])
def test_program_waits_for_the_operator_and_then_maneuvers(objects, wait):
    world = World(objects, control=Control.ACT)
    world.fly_to_alarm()
    countdown = []
    while not (decisions := world.step(None)):
        countdown.append(world.flight.advice["UAV #1"].act_in_s)
    assert len(countdown) * config.STEP_S == pytest.approx(wait)
    assert countdown[0] == pytest.approx(wait)
    assert countdown == sorted(countdown, reverse=True)
    assert decisions[0].startswith("програма")


def test_program_does_not_interfere_when_the_operator_answers():
    for objects in map(objects_of, load_scenarios().values()):
        acting, advising = World(objects, control=Control.ACT), World(objects)
        decisions = fly(acting, 20, "Вправо")
        assert decisions == fly(advising, 20, "Вправо")
        assert decisions
        assert acting.uav.position == advising.uav.position


@pytest.mark.parametrize("title", load_scenarios())
def test_program_keeps_the_uav_out_of_the_red_zone(title):
    """Навіть коли тривога починається за 2 секунди до зіткнення."""
    result = World(objects_of(load_scenarios()[title]), control=Control.ACT).fly(None)
    assert result["closest"] > config.ZONE_RADIUS["red"]
    assert all(decision.startswith("програма") for decision in result["decisions"])


def test_next_alarm_gives_the_operator_the_same_time_again():
    world = World(ASIDE, control=Control.ACT)
    assert len(fly(world, 40)) == 1
    assert world.uav.mode == "route"
    assert world.uav.unanswered_ticks == 0


def test_countdown_starts_when_the_program_is_allowed_to_act():
    """Режим змінили посеред тривоги, на яку оператор давно не відповідає: він однаково має побачити відлік."""
    world = World(ASIDE)
    world.fly_to_alarm()
    for _ in range(round(config.ANSWER_S / 2 / config.STEP_S)):
        assert world.step(None) == []
    world.flight.set_control(Control.ACT)
    assert world.flight.advice["UAV #1"].act_in_s == pytest.approx(config.ANSWER_S)


def test_program_stops_the_countdown_when_told_only_to_advise():
    world = World(ASIDE, control=Control.ACT)
    world.fly_to_alarm()
    world.step(None)
    world.flight.set_control(Control.ADVISE)
    assert world.flight.advice["UAV #1"].act_in_s is None
    assert not any(world.step(None) for _ in range(round(2 * config.ANSWER_S / config.STEP_S)))


# --- панель ---
@pytest.fixture
def window():
    return open_window(YELLOW)


def fly_window(window, seconds):
    if not window.flight.in_progress:
        window.sim_panel.btn_start.click()
    for _ in range(round(seconds / config.STEP_S)):
        window.scene3d.update_simulation_step()


def choose_control(window, control):
    window.sim_panel.control.setCurrentText(texts.CONTROL_MODES[control])


def shown(window):
    """Тексти, які зараз видно на панелі поради."""
    panel = window.advice_panel
    labels = (panel.last_decision, panel.title, panel.advised, panel.countdown, panel.also_waiting)
    return [label.text() for label in labels if not label.isHidden()]


def test_advice_is_shown_and_the_flight_goes_on(window):
    assert shown(window) == []
    fly_window(window, 0.05)
    title, advised = shown(window)
    assert title == "Жовта зона: UAV #1"
    assert re.fullmatch(r"Радимо «(Вправо|Вліво)»: під час маневру найближче буде \d+\u00a0м\.", advised)
    assert [button.isHidden() for button in window.advice_panel.buttons.values()] == [False] * 4
    assert window.scene3d.timer.isActive()
    before = window.flight.uav.position[2]
    fly_window(window, 1)
    assert window.flight.uav.position[2] > before


@pytest.mark.parametrize("paused", [False, True])
def test_chosen_maneuver_reaches_the_flight(window, paused):
    fly_window(window, 0.05)
    if paused:
        window.sim_panel.btn_pause.click()
    window.advice_panel.buttons[Maneuver.LEFT].click()
    assert shown(window)[0].startswith("UAV #1: обрано «Вліво», під час маневру найближче буде")
    if paused:
        assert window.flight.uav.mode == "route"
        window.sim_panel.btn_start.click()
    fly_window(window, 0.05)
    assert window.flight.uav.turn == config.TURN
    [decision] = shown(window)  # порада зникла, рішення лишилось
    assert decision.startswith("UAV #1: обрано «Вліво»")
    window.sim_panel.btn_stop.click()
    assert shown(window) == []


def test_program_says_what_it_did_itself(window):
    choose_control(window, "act")
    fly_window(window, 0.05)
    assert shown(window)[-1] == "Без відповіді програма маневруватиме сама через 3\u00a0с."
    fly_window(window, config.ANSWER_S)
    [decision] = shown(window)
    assert re.fullmatch(r"UAV #1: програма сама обрала «\w+», під час маневру найближче буде \d+\u00a0м\.", decision)


def test_impossible_maneuver_cannot_be_chosen():
    window = open_window([uav(y=50), plane(z=450)])
    window.flight.kyiv_map.set_min_altitudes({d.name: 45 for d in window.flight.kyiv_map.districts})
    fly_window(window, 0.05)
    buttons = window.advice_panel.buttons
    assert [m.value for m, button in buttons.items() if not button.isEnabled()] == ["descend"]


def test_red_zone_is_shown_first_and_nobody_is_forgotten():
    far = [uav(x=3000, name="UAV #2"), plane(x=3000, z=100, name="Plane #2")]
    window = open_window([*YELLOW, *far])
    fly_window(window, 0.05)
    assert shown(window)[0] == "Червона зона: UAV #2"
    assert shown(window)[-1] == "Ще чекають на відповідь: UAV #1."
    window.advice_panel.buttons[Maneuver.RIGHT].click()
    fly_window(window, 0.05)
    assert window.flight.uavs[1].turn == -config.TURN
    assert window.flight.uavs[0].turn == 0
    assert shown(window)[1] == "Жовта зона: UAV #1"


def test_click_meant_for_one_uav_does_not_turn_another():
    """Оператор натискає двічі, а між натисканнями на панелі з'явився інший БПЛА."""
    window = open_window([*YELLOW, uav(x=3000, name="UAV #2"), plane(x=3000, z=450, name="Plane #2")])
    fly_window(window, 0.05)
    panel, button = window.advice_panel, window.advice_panel.buttons[Maneuver.LEFT]
    button.click()
    fly_window(window, 0.05)
    assert panel.advice.uav.name == "UAV #2"
    button.click()
    fly_window(window, 0.05)
    assert [uav.turn for uav in window.flight.uavs] == [config.TURN, 0]
    panel.lock.stop()  # час минув
    panel.lock.timeout.emit()
    button.click()
    fly_window(window, 0.05)
    assert [uav.turn for uav in window.flight.uavs] == [config.TURN, config.TURN]


def test_choice_that_came_too_late_is_not_shown_as_done(window):
    fly_window(window, 0.05)
    window.advice_panel.buttons[Maneuver.LEFT].click()
    window.flight.others(window.flight.uav)[0].position[2] = 5000.0  # загроза минула
    fly_window(window, 0.05)
    assert window.flight.uav.turn == 0
    assert shown(window) == []


def test_every_maneuver_of_the_program_is_named():
    """Навіть коли між маневрами двох БПЛА минула одна двадцята секунди."""
    window = open_window([*YELLOW, uav(x=3000, name="UAV #2"), plane(x=3000, z=450, name="Plane #2")])
    choose_control(window, "act")
    fly_window(window, config.ANSWER_S + 0.05)
    [decisions] = shown(window)
    assert sorted(re.findall(r"(UAV #\d): програма сама обрала", decisions)) == ["UAV #1", "UAV #2"]


def test_countdown_follows_the_switch_even_on_pause(window):
    fly_window(window, 0.05)
    window.sim_panel.btn_pause.click()
    choose_control(window, "act")
    assert shown(window)[-1] == "Без відповіді програма маневруватиме сама через 3\u00a0с."
    choose_control(window, "advise")
    assert len(shown(window)) == 2


def test_answer_is_not_kept_for_the_next_alarm(window):
    """Натиснуто, коли тривога вже минула: наступну загрозу оператор має побачити сам."""
    window.sim_panel.btn_start.click()
    window.scene3d.answer("UAV #1", Maneuver.LEFT)
    window.flight.others(window.flight.uav)[0].position[2] = 5000.0
    fly_window(window, 0.05)
    window.flight.others(window.flight.uav)[0].position[2] = 450.0
    fly_window(window, 0.05)
    assert window.flight.uav.turn == 0


# --- режим у файлі ---
def test_program_only_advises_until_told_otherwise():
    window = open_window()
    assert window.flight.control == Control.ADVISE
    assert window.sim_panel.control.currentText() == "лише радить"


def test_control_is_saved_with_the_project(path):
    window = open_window(YELLOW)
    choose_control(window, "act")
    assert window.flight.control == Control.ACT
    assert window.project.changed
    window.save_project()
    assert not window.project.changed

    opened = open_window()
    opened.open_project()
    assert opened.flight.control == Control.ACT
    assert opened.sim_panel.control.currentText() == "маневрує сама"
    opened.new_project()
    assert opened.flight.control == Control.ADVISE
    assert opened.sim_panel.control.currentText() == "лише радить"


def test_old_file_opens_in_the_advising_mode(path):
    window = open_window(YELLOW)
    window.save_project()
    with open(path, encoding="utf-8") as f:
        scenario = json.load(f)
    del scenario["control"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scenario, f)
    choose_control(window, "act")
    window.project.mark_saved()
    window.open_project()
    assert window.flight.control == Control.ADVISE


def test_every_mode_has_a_text():
    assert set(texts.CONTROL_MODES) == set(Control)
    assert set(texts.MANEUVERS) == set(Maneuver)
    assert len(MANEUVERS) == 4
