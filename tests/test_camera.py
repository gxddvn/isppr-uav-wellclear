"""Камера й миша: що видно на екрані й що робить рух миші чи тачпада."""

import numpy as np
import pytest
from PyQt6.QtCore import Qt

from app.scene3d.camera import view_of
from core import config
from tests.ui import (
    LEFT,
    RIGHT,
    SHIFT,
    RecordedGL,
    click,
    drag,
    move,
    on_screen,
    open_scene,
    open_window,
    press,
    release,
    scroll,
)
from tests.world import plane, uav


@pytest.fixture
def gl(monkeypatch):
    return RecordedGL(monkeypatch)


def seen_from_camera(calls, point):
    """Де точка світу в очах камери: праворуч, угору й назад від неї, метри. Рахує так само, як OpenGL."""
    [matrix] = [args[0] for name, *args in calls if name == "glMultMatrixf"]
    shift = next(args for name, *args in calls if name == "glTranslatef")  # решта — місця об'єктів
    return (np.array(matrix).reshape(4, 4, order="F") @ [*np.add(point, shift), 1])[:3]


@pytest.mark.parametrize("yaw", range(-180, 180, 30))
@pytest.mark.parametrize("pitch", [0, 25, 60, 89])
def test_uav_stays_in_the_center_and_vertical_stays_vertical_when_the_camera_turns(gl, yaw, pitch):
    scene = open_scene([uav(x=700, y=60, z=-300)])
    scene.camera_yaw, scene.camera_pitch = float(yaw), float(pitch)
    calls = gl.draw(scene)
    assert seen_from_camera(calls, (700, 60, -300)) == pytest.approx([0, 0, -scene.camera_distance], abs=1e-3)
    above = seen_from_camera(calls, (700, 70, -300))
    assert above[0] == pytest.approx(0, abs=1e-3)
    assert above[1] > 0


# --- камера ---
@pytest.mark.parametrize("altitude", [0, 5, 60])
@pytest.mark.parametrize("distance", [20, 400, 40_000])
def test_camera_never_goes_below_the_ground(altitude, distance):
    scene = open_scene([uav(y=altitude)])
    scene.camera_distance = distance
    drag(scene, (5, 5), (0, -2000))  # щосили вгору: камера йде вниз
    assert view_of(scene).eye[1] >= config.CAMERA_MIN_HEIGHT - 1e-6
    scene.objects[0].altitude = scene.objects[0].position[1] = 0.0  # апарат опустився, а нахил той самий
    assert view_of(scene).eye[1] >= config.CAMERA_MIN_HEIGHT - 1e-6
    drag(scene, (5, 5), (0, 20))
    assert view_of(scene).eye[1] > config.CAMERA_MIN_HEIGHT  # не застрягла: назад рушає одразу


@pytest.mark.parametrize("button, start", [(RIGHT, (400, 300)), (LEFT, (5, 5))])
def test_scene_follows_the_cursor_when_the_camera_turns(button, start):
    """Права кнопка повертає камеру звідусіль, ліва — з порожнього місця: на тачпаді так зручніше."""
    scene = open_scene([uav()])
    near = 0, 50, -100  # між камерою і БПЛА
    x, y = on_screen(scene, near)
    drag(scene, start, (40, 0), button)
    assert on_screen(scene, near)[0] > x + 10
    drag(scene, start, (-40, 0), button)
    assert on_screen(scene, near) == pytest.approx((x, y))
    drag(scene, start, (0, 40), button)
    assert on_screen(scene, near)[1] > y + 10
    assert scene.objects[0].position == [0, 50, 0]


@pytest.mark.parametrize("parts", [1, 10])
def test_zoom_depends_on_how_far_the_wheel_turned(parts):
    """Тачпад ділить той самий рух на багато дрібних частин."""
    scene = open_scene([uav()])
    for _ in range(parts):
        scroll(scene, 240 // parts)
    assert scene.camera_distance == pytest.approx(400 * 0.9**2)
    for _ in range(parts):
        scroll(scene, -240 // parts)
    assert scene.camera_distance == pytest.approx(400)


def test_sideways_scroll_does_not_move_the_camera():
    scene = open_scene([uav()])
    scroll(scene, 0, dx=300)
    assert scene.camera_distance == 400


# --- вибір і перетягування ---
SCENE = [
    uav(y=50),
    plane(x=60, y=70, z=80),
    {"id": "Tower", "type": "CylinderModel", "position": [-90, 0, 60], "rotation": [0, 0, 0]},
    {"id": "Ball", "type": "SphereModel", "position": [80, 0, -60], "rotation": [0, 0, 0]},
]
MIDDLES = {"UAV #1": (0, 50, 0), "Plane #1": (60, 70, 80), "Tower": (-90, 40, 60), "Ball": (80, 20, -60)}
TURNS = [(-180, 25), (-60, 40), (0, 10), (100, 80)]


@pytest.fixture
def window():
    return open_window(SCENE)


def look(scene, yaw, pitch=25, distance=400):
    scene.camera_yaw, scene.camera_pitch, scene.camera_distance = float(yaw), float(pitch), float(distance)


@pytest.mark.parametrize("name", MIDDLES)
@pytest.mark.parametrize("yaw, pitch", TURNS)
def test_click_selects_the_object_under_the_cursor(window, name, yaw, pitch):
    look(window.scene3d, yaw, pitch)
    window.model_browser.select(None)
    click(window.scene3d, *on_screen(window.scene3d, MIDDLES[name]))
    assert window.scene3d.selected.name == name
    assert window.model_browser.list.currentItem().text() == name
    assert window.properties_panel.current_model.name == name


def test_click_on_an_empty_place_clears_the_selection(window):
    assert window.scene3d.selected
    click(window.scene3d, 5, 5)
    assert window.scene3d.selected is window.properties_panel.current_model is None
    assert window.model_browser.list.currentItem() is None
    assert not window.model_browser.btn_delete.isEnabled()


def test_aircraft_can_be_selected_from_far_away(window):
    """Здалеку апарат намальовано збільшеним, але влучити точно все одно важко."""
    look(window.scene3d, -180, 60, distance=40_000)
    window.scene3d.objects[1].position[0] = 9000.0
    x, y = on_screen(window.scene3d, window.scene3d.objects[1].position)
    click(window.scene3d, x + 15, y)
    assert window.scene3d.selected.name == "Plane #1"
    click(window.scene3d, x + 60, y)
    assert window.scene3d.selected is None


def test_object_behind_the_uav_is_selected_when_the_whole_city_is_seen(window):
    look(window.scene3d, -180, 25, distance=config.CAMERA_DISTANCE_RANGE[1])
    tower = window.scene3d.objects[2]
    tower.position[2] = 12_000.0
    click(window.scene3d, *on_screen(window.scene3d, tower.position))
    assert window.scene3d.selected is tower


def test_object_in_front_is_selected(window):
    """Вежа між камерою і БПЛА його затуляє."""
    window.scene3d.objects[2].position[:] = 0.0, 0.0, -100.0
    window.scene3d.camera_pitch = 0.0
    click(window.scene3d, *on_screen(window.scene3d, MIDDLES["UAV #1"]))
    assert window.scene3d.selected.name == "Tower"


@pytest.mark.parametrize("name", MIDDLES)
@pytest.mark.parametrize("yaw, pitch", TURNS)
def test_dragged_object_follows_the_cursor(window, name, yaw, pitch):
    scene = window.scene3d
    look(scene, yaw, pitch)
    obj = next(o for o in scene.objects if o.name == name)
    others = [list(o.position) for o in scene.objects if o is not obj]
    altitude = obj.position[1]
    x, y = on_screen(scene, MIDDLES[name])
    middle = np.array(MIDDLES[name]) - obj.position
    press(scene, x, y)
    move(scene, x + 30, y - 15)
    assert on_screen(scene, middle + obj.position) == pytest.approx((x + 30, y - 15), abs=4)
    release(scene, x + 30, y - 15)
    assert obj.position[1] == altitude
    assert [list(o.position) for o in scene.objects if o is not obj] == others
    assert scene.camera_target == (scene.objects[0].position[0], 50, scene.objects[0].position[2])


def test_dragging_an_empty_place_moves_no_objects(window):
    """Раніше так зсувалося те, що вибрано, хоч би де натиснули."""
    before = [list(o.position) for o in window.scene3d.objects]
    drag(window.scene3d, (5, 5), (200, 100))
    drag(window.scene3d, (5, 5), (200, 100), modifiers=SHIFT)
    assert [list(o.position) for o in window.scene3d.objects] == before
    assert window.scene3d.selected.name == "UAV #1"  # повернули камеру — вибір лишився


def test_trembling_hand_does_not_move_the_object(window):
    x, y = on_screen(window.scene3d, MIDDLES["Ball"])
    drag(window.scene3d, (x, y), (2, -3))
    assert window.scene3d.selected.name == "Ball"
    assert window.scene3d.selected.position == [80, 0, -60]


def test_shift_turns_only_the_object_under_the_cursor(window):
    drag(window.scene3d, on_screen(window.scene3d, MIDDLES["Plane #1"]), (40, 0), modifiers=SHIFT)
    uav_, plane_ = window.scene3d.objects[:2]
    assert (uav_.course, plane_.course) == (0, 180 + 40 * config.ROTATE_DEG_PER_PIXEL)


def test_objects_can_be_selected_but_not_moved_during_the_flight(window):
    window.sim_panel.btn_start.click()
    before = [list(o.position) for o in window.scene3d.objects]
    drag(window.scene3d, on_screen(window.scene3d, MIDDLES["Tower"]), (60, 30))
    assert window.scene3d.selected.name == "Tower"
    assert [list(o.position) for o in window.scene3d.objects] == before
    assert window.scene3d.camera_yaw != config.CAMERA_YAW  # натомість повертається камера


def test_lost_release_does_not_glue_the_object_to_the_cursor(window):
    """Кнопку відпустили над іншим вікном: сцена цього не почула."""
    x, y = on_screen(window.scene3d, MIDDLES["Ball"])
    press(window.scene3d, x, y)
    move(window.scene3d, x + 30, y)
    place = list(window.scene3d.selected.position)
    move(window.scene3d, x + 90, y, held=Qt.MouseButton.NoButton)
    move(window.scene3d, x + 90, y + 50, held=Qt.MouseButton.NoButton)
    assert window.scene3d.selected.position == place
    assert window.scene3d.held_target is None


@pytest.mark.parametrize("pitch", [-5, 0, 1, 25])
def test_object_does_not_fly_away_when_dragged_to_the_horizon(window, pitch):
    scene = window.scene3d
    look(scene, -180, pitch)
    drag(scene, on_screen(scene, MIDDLES["UAV #1"]), (0, -290))
    x, _, z = scene.objects[0].position
    assert x == pytest.approx(0, abs=1e-6)
    assert abs(z) < 5 * 400


def test_next_press_works_after_a_lost_release(window):
    press(window.scene3d, *on_screen(window.scene3d, MIDDLES["Ball"]))
    click(window.scene3d, *on_screen(window.scene3d, MIDDLES["Tower"]))
    assert window.scene3d.selected.name == "Tower"


def test_second_button_does_not_interrupt_the_drag(window):
    scene = window.scene3d
    x, y = on_screen(scene, MIDDLES["Ball"])
    press(scene, x, y)
    move(scene, x + 30, y)
    before = scene.selected.position[0]
    press(scene, x + 30, y, RIGHT, held=LEFT | RIGHT)
    release(scene, x + 30, y, RIGHT)
    move(scene, x + 60, y)
    assert scene.selected.position[0] != before
    assert scene.camera_yaw == config.CAMERA_YAW
