"""Кнопки й рядок стану показують те, що справді відбувається з польотом, а не яку кнопку натиснули."""

import pytest
from PyQt6.QtWidgets import QFileDialog

from app import texts
from app.scene3d.scene3d import State
from core.maneuvers import Maneuver
from tests.ui import open_window
from tests.world import plane, uav

THREAT = [uav(), plane(z=450)]
CALM = [uav(), plane(z=5000)]
ENABLED = {
    State.STOPPED: ["start"],
    State.RUNNING: ["pause", "stop"],
    State.WAITING: ["pause", "stop"],
    State.PAUSED: ["start", "stop"],
}


def state(window):
    """Стан сцени. Перевіряє, що все у вікні показує саме його."""
    panel, now = window.sim_panel, window.scene3d.state
    buttons = {"start": panel.btn_start, "pause": panel.btn_pause, "stop": panel.btn_stop}
    assert [name for name, button in buttons.items() if button.isEnabled()] == ENABLED[now]
    assert window.state_label.text() == texts.STATES[now]
    assert window.scene3d.timer.isActive() == (now in (State.RUNNING, State.WAITING))
    assert window.properties_panel.isEnabled() == (now == State.STOPPED)
    assert window.locked_hint.isHidden() == (now == State.STOPPED)
    return now


def test_buttons_and_status_follow_the_flight():
    window = open_window(CALM)
    panel, scene = window.sim_panel, window.scene3d
    assert state(window) == State.STOPPED
    panel.btn_start.click()
    assert state(window) == State.RUNNING
    panel.btn_pause.click()
    assert state(window) == State.PAUSED
    panel.btn_start.click()
    scene.update_simulation_step()
    assert state(window) == State.RUNNING
    panel.btn_stop.click()
    assert state(window) == State.STOPPED


def test_advice_that_waits_is_a_state_of_its_own():
    window = open_window(THREAT)
    scene = window.scene3d
    window.sim_panel.btn_start.click()
    scene.update_simulation_step()
    assert state(window) == State.WAITING
    window.sim_panel.btn_pause.click()
    assert state(window) == State.PAUSED
    window.sim_panel.btn_start.click()
    assert state(window) == State.WAITING
    window.advice_panel.buttons[Maneuver.LEFT].click()
    scene.update_simulation_step()
    assert state(window) == State.RUNNING


@pytest.mark.parametrize("objects", [[], [plane()], [uav(speed=0)], [uav(y=1)]])
def test_refused_start_does_not_look_like_a_flight(messages, objects):
    window = open_window(objects)
    window.flight.kyiv_map.set_min_altitudes({d.name: 30 for d in window.flight.kyiv_map.districts})
    window.sim_panel.btn_start.click()
    assert len(messages) == 1
    assert state(window) == State.STOPPED


def test_flight_waits_while_a_question_is_open(monkeypatch):
    """Вікно з питанням зупиняє політ, а «Скасувати» продовжує його: раніше програма здавалася завислою."""
    window = open_window(CALM)
    window.sim_panel.btn_start.click()
    seen = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (seen.append(state(window)) or "", ""))
    window.save_project()
    assert seen == [State.PAUSED]
    assert state(window) == State.RUNNING


def test_new_scene_ends_the_flight(path):
    window = open_window(CALM)
    window.save_project()
    window.sim_panel.btn_start.click()
    window.open_project()
    assert state(window) == State.STOPPED
    window.sim_panel.btn_start.click()
    window.sim_panel.btn_pause.click()
    window.new_project()
    assert state(window) == State.STOPPED


def test_error_in_a_step_is_seen_as_a_pause(monkeypatch):
    window = open_window(CALM)
    window.sim_panel.btn_start.click()

    def broken(*args):
        raise RuntimeError

    monkeypatch.setattr(window.flight, "step", broken)
    with pytest.raises(RuntimeError):
        window.scene3d.update_simulation_step()
    assert state(window) == State.PAUSED


def test_news_disappears_and_the_state_stays(monkeypatch, path):
    window = open_window(CALM)
    news = []
    monkeypatch.setattr(window.status_bar, "showMessage", lambda text, ms=0: news.append((text, ms)))
    window.save_project()
    window.open_project()
    window.toggle_console(False)
    window.new_project()
    assert [text for text, _ in news] == [
        "Проєкт збережено",
        f"Відкрито {path}",
        "Консоль приховано",
        "Новий проєкт створено",
    ]
    assert all(ms > 0 for _, ms in news)  # інакше «Відкрито …» висіло б і після наступної сцени
    assert state(window) == State.STOPPED


def test_chosen_speed_is_written_next_to_the_slider(path):
    window = open_window(CALM)
    panel = window.sim_panel
    assert panel.speed_label.text() == "Швидкість симуляції: ×1.0"
    panel.speed_slider.setValue(8)
    assert panel.speed_label.text() == "Швидкість симуляції: ×1.6"
    assert window.flight.speed_factor == 1.6
    window.save_project()
    panel.speed_slider.setValue(1)
    window.project.mark_saved()
    window.open_project()
    assert panel.speed_label.text() == "Швидкість симуляції: ×1.6"


def test_every_state_has_a_text():
    assert list(texts.STATES) == [str(state) for state in State]
