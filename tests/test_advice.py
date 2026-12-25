"""Хто маневрує, коли є загроза: програма лише радить або, якщо оператор мовчить, діє сама."""

import json
import re

import numpy as np
import pytest
from PyQt6.QtWidgets import QApplication

import app.scene3d.uav as uav_module
from app import texts
from core import config
from core.flight import Control
from core.maneuvers import Maneuver
from core.objects import Mode
from core.risk_model import Level, level_of, risk_at
from tests.golden import load_scenarios, objects_of
from tests.ui import open_window
from tests.world import MANEUVERS, World, plane, template, uav

YELLOW = [uav(), plane(z=450)]  # летять назустріч, тривога одразу: до зіткнення 5 секунд
RED = [uav(), plane(z=150)]  # менше двох
LEVEL_COLORS = {Level.SAFE: "#2e7d32", Level.WARNING: "#ffd54f", Level.DANGER: "#c62828"}  # зі style.qss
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


@pytest.mark.parametrize("thinks", [0, 9, 18])
def test_chosen_maneuver_names_the_distance_that_will_really_be(thinks):
    """Числа поради оновлюються двічі на секунду. Доки оператор думав, вони застаріли б на 20 метрів."""
    world = World(template("Uav_Scenario_1.json"), ml_risk=None)
    world.start()
    silence = iter([None] * thinks)
    chosen = None
    while not chosen:
        [step] = world.flight.step(lambda _, options: next(silence, options[0]))
        chosen = step.by_operator
    closest = [world.distance()]
    while world.uav.mode == Mode.MANEUVER:
        world.step(operator=None)
        closest.append(world.distance())
    assert chosen.closest == pytest.approx(min(closest), abs=0.5)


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


def visible(*labels):
    return [label.text() for label in labels if not label.isHidden()]


def shown(window):
    """Порада й рішення, які зараз видно на панелі."""
    panel = window.advice_panel
    return visible(panel.last_decision, panel.advised, panel.countdown, panel.also_waiting)


def alarm(window):
    """Рівень тривоги на панелі, від кого загроза і хто ще в тривозі."""
    panel = window.advice_panel
    return visible(panel.level, panel.threat, panel.also_in_alarm)


def test_advice_is_shown_and_the_flight_goes_on(window):
    assert shown(window) == []
    fly_window(window, 0.05)
    [advised] = shown(window)
    assert alarm(window)[0] == "Жовта зона: UAV #1"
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
    assert alarm(window)[0] == "Червона зона: UAV #2"
    assert shown(window)[-1] == "Ще чекають на відповідь: UAV #1."
    assert len(alarm(window)) == 2  # UAV #1 уже названо, вдруге не треба
    window.advice_panel.buttons[Maneuver.RIGHT].click()
    fly_window(window, 0.05)
    assert window.flight.uavs[1].turn == -config.TURN
    assert window.flight.uavs[0].turn == 0
    assert alarm(window)[0] == "Жовта зона: UAV #1"
    assert alarm(window)[-1] == "Ще в тривозі: UAV #2."  # відповідь є, а небезпека ще не минула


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
    assert len(shown(window)) == 1


def test_answer_is_not_kept_for_the_next_alarm(window):
    """Натиснуто, коли тривога вже минула: наступну загрозу оператор має побачити сам."""
    window.sim_panel.btn_start.click()
    window.scene3d.answer("UAV #1", Maneuver.LEFT)
    window.flight.others(window.flight.uav)[0].position[2] = 5000.0
    fly_window(window, 0.05)
    window.flight.others(window.flight.uav)[0].position[2] = 450.0
    fly_window(window, 0.05)
    assert window.flight.uav.turn == 0


# --- рівень тривоги ---
def background(label):
    """Колір, яким насправді намальовано фон напису."""
    label.window().show()
    QApplication.processEvents()
    return label.grab().toImage().pixelColor(2, label.height() // 2).name()


@pytest.mark.parametrize(
    "z, level, title",
    [
        (2000, Level.SAFE, "Тривоги немає"),
        (450, Level.WARNING, "Жовта зона: UAV #1"),
        (150, Level.DANGER, "Червона зона: UAV #1"),
    ],
)
def test_level_of_the_alarm_is_seen_without_the_console(app_theme, z, level, title):
    window = open_window([uav(), plane(z=z)])
    assert alarm(window) == []
    fly_window(window, 0.05)
    assert alarm(window)[0] == title
    assert background(window.advice_panel.level) == LEVEL_COLORS[level]
    assert window.scene3d.levels == {"UAV #1": level}
    window.sim_panel.btn_stop.click()
    assert alarm(window) == []
    assert window.scene3d.levels == {}


def test_color_follows_the_level(app_theme):
    window = open_window([uav(), plane(z=450)])
    other = window.flight.objects[1]
    for z, level in ((450, Level.WARNING), (100, Level.DANGER), (3000, Level.SAFE), (450, Level.WARNING)):
        other.position[2] = float(z)
        fly_window(window, 0.05)
        assert background(window.advice_panel.level) == LEVEL_COLORS[level]


@pytest.mark.parametrize(
    "other, text",
    [
        (plane(x=50, z=450), "Plane #1: зараз 453\u00a0м, через 6\u00a0с буде 50\u00a0м."),
        (plane(x=100, course=0, speed=100), "Plane #1: зараз 100\u00a0м, ближче не стане."),
        (plane(z=-400), "Plane #1: зараз 400\u00a0м, ближче не стане."),
        (plane(x=10, z=30), "Plane #1: зараз 32\u00a0м, через 1\u00a0с буде 10\u00a0м."),  # менше пів секунди
    ],
)
def test_threat_is_described_in_words(other, text):
    window = open_window([uav(speed=100), other])
    fly_window(window, 0.05)
    assert alarm(window)[1] == text


def test_nearest_object_is_named_while_nobody_is_dangerous():
    window = open_window([uav(), plane(z=5000, name="Далекий"), plane(z=-3000, name="Ближчий")])
    fly_window(window, 0.05)
    assert alarm(window)[1].startswith("Ближчий: ")
    alone = open_window([uav()])
    fly_window(alone, 0.05)
    assert alarm(alone) == ["Тривоги немає", "Поруч нікого немає."]


def test_numbers_of_the_threat_can_be_read():
    """Двадцять оновлень на секунду прочитати неможливо."""
    window = open_window([uav(), plane(z=2000)])
    texts_seen = set()
    for _ in range(round(2 / config.STEP_S)):
        fly_window(window, config.STEP_S)
        texts_seen.add(alarm(window)[1])
    assert 3 <= len(texts_seen) <= 2 / config.ADVICE_REFRESH_S + 1


def test_ring_of_the_alarm_stands_out_on_the_scene(monkeypatch):
    rings = {}
    monkeypatch.setattr(uav_module, "draw_ring", lambda *_, color, alpha, **__: rings.update({color: alpha}))
    window = open_window(YELLOW)
    model = window.flight.uav
    faint = {}
    model.draw_surroundings()
    faint.update(rings)
    assert len(set(faint.values())) == 1
    for level in Level:
        model.draw_surroundings(level)
        brighter = [name for name, color in uav_module.ZONE_COLORS.items() if rings[color] > faint[color]]
        assert brighter == ([] if level == Level.SAFE else [level])


def test_every_level_has_a_text_a_ring_and_a_color():
    assert list(texts.LEVELS) == list(uav_module.ZONE_COLORS) == [str(level) for level in Level]
    assert set(config.ZONE_RADIUS) == set(Level)


def test_level_matches_the_border_of_the_zone():
    """Рівень і кільце на сцені не можуть казати різне."""
    zones = config.ZONE_RADIUS
    for border, outside, inside in (("yellow", Level.SAFE, Level.WARNING), ("red", Level.WARNING, Level.DANGER)):
        risks = risk_at(np.array([zones[border] + 0.01, zones[border] - 0.01]), zones)
        assert [level_of(risk) for risk in risks] == [outside, inside]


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
