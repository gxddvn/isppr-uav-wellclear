import json
import math
import time
from pathlib import Path

import pytest
from speed import SLOWER

from omyn.contract.samples import two_drones
from omyn.core.world import (
    Aircraft,
    AtEnd,
    City,
    Control,
    District,
    FaultCode,
    Kind,
    Obstacle,
    ObstacleKind,
    Place,
    Scenario,
    Waypoint,
)
from omyn.data import KYIV
from omyn.data.demos import DEMOS
from omyn.data.geography import Projection
from omyn.data.old_project import OLD_CENTER, OLD_METRES
from omyn.data.project import (
    Project,
    ProjectError,
    ProjectProblem,
    moved_to,
    read_project,
    read_text,
    write_project,
    write_text,
)

SAMPLES = Path(__file__).parent / "projects"
VERSION_1 = Project(
    "Зразок версії 1",
    Scenario(
        aircraft=(
            Aircraft(
                "a1",
                Kind.QUADCOPTER,
                1,
                Place(-205, 1400, 60, 35),
                16.7,
                route=(Waypoint(120, 1480, 120), Waypoint(400, 1700, 80, speed=12)),
                at_end=AtEnd.HOVER,
                name="Розвідник",
            ),
            Aircraft("a2", Kind.HELICOPTER, 1, Place(4700, 1330, 125, 270), 55),
        ),
        obstacles=(Obstacle("o3", ObstacleKind.ZONE, 1, -600, 2000, 170, 250, bottom=20, name="Стадіон"),),
        city=City("relation/421866", "Київ", (50.4501, 30.5234)),
        min_altitude=35,
        districts={"relation/1": 45},
        control=Control.ACT,
    ),
)


# --- зберегти й відкрити ---
@pytest.mark.parametrize("scenario", [*DEMOS.values(), two_drones(), VERSION_1.scenario, Scenario()])
def test_saved_project_opens_the_same(scenario, tmp_path):
    path = tmp_path / "Мій проєкт.json"
    write_project(path, Project("Мій проєкт", scenario))
    assert read_project(path, ()) == Project("Мій проєкт", scenario)
    assert [file.name for file in tmp_path.iterdir()] == [path.name]  # чернетки не лишилося


def test_version_1_opens_forever():
    """Цей файл не міняй: він показує, що старі проєкти ще відкриваються."""
    path = SAMPLES / "version_1.json"
    assert read_project(path, ()) == VERSION_1
    assert write_text(VERSION_1) == path.read_text(encoding="utf-8")


def test_usual_names_are_not_in_the_file():
    text = write_text(Project("", two_drones()))
    assert "name" not in json.loads(text)["aircraft"][0]
    assert "null" not in text


def test_project_without_a_name_is_called_like_its_file(tmp_path):
    path = tmp_path / "Вечір.json"
    path.write_text(write_text(Project("", Scenario())), encoding="utf-8")
    assert read_project(path, ()).name == "Вечір"


def test_failed_write_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "проєкт.json"
    write_project(path, VERSION_1)
    before = path.read_bytes()

    def broken(self, target):
        raise PermissionError

    monkeypatch.setattr(Path, "replace", broken)
    with pytest.raises(ProjectError) as caught:
        write_project(path, Project("Інший", Scenario()))
    assert caught.value.problem is ProjectProblem.CANNOT_WRITE
    assert path.read_bytes() == before
    assert [file.name for file in tmp_path.iterdir()] == [path.name]


def test_folder_that_is_not_there(tmp_path):
    with pytest.raises(ProjectError) as caught:
        write_project(tmp_path / "немає" / "проєкт.json", VERSION_1)
    assert caught.value.problem is ProjectProblem.CANNOT_WRITE
    for path in (tmp_path / "немає.json", tmp_path):
        with pytest.raises(ProjectError) as caught:
            read_project(path, ())
        assert caught.value.problem is ProjectProblem.CANNOT_READ


# --- зламані файли ---
def changed(change):
    data = json.loads(write_text(VERSION_1))
    change(data)
    return json.dumps(data)


@pytest.mark.parametrize(
    ("text", "problem", "where"),
    [
        ("", ProjectProblem.NOT_A_PROJECT, None),
        ("{", ProjectProblem.NOT_A_PROJECT, None),
        ("[" * 100_000, ProjectProblem.NOT_A_PROJECT, None),
        ("[]", ProjectProblem.NOT_A_PROJECT, None),
        ('{"objects": 5}', ProjectProblem.NOT_A_PROJECT, None),
        ('{"format": "інше", "objects": []}', ProjectProblem.NOT_A_PROJECT, None),
        ('{"format": "omyn"}', ProjectProblem.DAMAGED, "version"),
        ('{"objects": [], "name": "\\ud800"}', ProjectProblem.NOT_A_PROJECT, None),  # половинка символа
        (changed(lambda data: data["aircraft"][0].update(name="\ud83d")), ProjectProblem.NOT_A_PROJECT, None),
        (changed(lambda data: data.update(version=2)), ProjectProblem.NEWER_PROGRAM, None),
        (changed(lambda data: data.update(version=2, aircraft="інакше")), ProjectProblem.NEWER_PROGRAM, None),
        (changed(lambda data: data.update(version=0)), ProjectProblem.DAMAGED, "version"),
        (changed(lambda data: data.pop("aircraft")), ProjectProblem.DAMAGED, "aircraft"),
        (changed(lambda data: data["aircraft"][1].pop("speed")), ProjectProblem.DAMAGED, "aircraft.1.speed"),
        (changed(lambda data: data["aircraft"][0].update(kind="дракон")), ProjectProblem.DAMAGED, "aircraft.0.kind"),
        (
            changed(lambda data: data["aircraft"][0]["route"][1].update(x="десь")),
            ProjectProblem.DAMAGED,
            "aircraft.0.route.1.x",
        ),
        ('{"objects": [{"id": "UAV #1", "type": "Ракета"}]}', ProjectProblem.DAMAGED, "objects.0.type"),
        ('{"objects": [{"id": "UAV #1", "type": "UAV"}]}', ProjectProblem.DAMAGED, "objects.0.position"),
    ],
)
def test_broken_file_is_explained(text, problem, where):
    with pytest.raises(ProjectError) as caught:
        read_text(text, ())
    assert (caught.value.problem, caught.value.where) == (problem, where)


@pytest.mark.parametrize(
    ("change", "code", "id"),
    [
        (lambda data: data["aircraft"][0].update(speed=500), FaultCode.BAD_SPEED, "a1"),
        (lambda data: data["aircraft"][0]["start"].update(x=math.nan), FaultCode.BAD_PLACE, "a1"),
        (lambda data: data["aircraft"][1].update(id="a1"), FaultCode.SAME_ID, "a1"),
        (lambda data: data["obstacles"][0].update(radius=-3), FaultCode.BAD_SIZE, "o3"),
        (lambda data: data["districts"].update({"relation/1": -1}), FaultCode.BAD_ALTITUDE, "relation/1"),
    ],
)
def test_impossible_numbers_are_explained(change, code, id):
    with pytest.raises(ProjectError) as caught:
        read_text(changed(change), ())
    assert caught.value.problem is ProjectProblem.DAMAGED
    assert (caught.value.fault.code, caught.value.fault.id) == (code, id)


def test_center_of_a_city_must_be_on_the_earth():
    with pytest.raises(ProjectError) as caught:
        read_text(changed(lambda data: data["city"].update(center=[500, math.nan])), ())
    assert caught.value.fault.code is FaultCode.BAD_PLACE


def test_project_from_a_map_with_another_center():
    """На іншому комп'ютері центр того самого міста може бути трохи не там. Апарати лишаються над своїми вулицями."""
    here = City("relation/421866", "Київ", (50.46, 30.50))
    moved = moved_to(here, VERSION_1.scenario)
    assert moved.city == here
    old_map, new_map = Projection(*VERSION_1.scenario.city.center), Projection(*here.center)
    places = [
        ((one.x, one.y), (other.x, other.y))
        for one, other in (
            (VERSION_1.scenario.aircraft[0].start, moved.aircraft[0].start),
            (VERSION_1.scenario.aircraft[0].route[1], moved.aircraft[0].route[1]),
            (VERSION_1.scenario.obstacles[0], moved.obstacles[0]),
        )
    ]
    for before, after in places:
        assert old_map.to_degrees(*before) == pytest.approx(new_map.to_degrees(*after), abs=1e-5)  # до метра
    assert moved_to(VERSION_1.scenario.city, VERSION_1.scenario) == VERSION_1.scenario


def test_huge_old_file_is_refused_at_once():
    one = {"id": "", "type": "UAV", "position": [0, 50, 0]}
    text = json.dumps({"objects": [one | {"id": f"UAV #{number}"} for number in range(1, 20_000)]})
    begins = time.process_time()
    with pytest.raises(ProjectError) as caught:
        read_text(text, ())
    assert caught.value.fault.code is FaultCode.TOO_MANY
    assert time.process_time() - begins < 1 * SLOWER


def test_huge_file_is_not_read(tmp_path, monkeypatch):
    monkeypatch.setattr("omyn.data.project.MOST_BYTES", 100)
    write_project(tmp_path / "проєкт.json", VERSION_1)
    with pytest.raises(ProjectError) as caught:
        read_project(tmp_path / "проєкт.json", ())
    assert caught.value.problem is ProjectProblem.NOT_A_PROJECT


def test_picture_is_not_a_project(tmp_path):
    path = tmp_path / "фото.json"
    path.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
    with pytest.raises(ProjectError) as caught:
        read_project(path, ())
    assert caught.value.problem is ProjectProblem.NOT_A_PROJECT


# --- файли старої програми ---
def old_degrees(x, z):
    """Де це місце було на старій карті. Формула — з core/kyiv_map.py у версії 0.9.0."""
    latitude, longitude = OLD_CENTER
    return latitude + z / OLD_METRES, longitude - x / (OLD_METRES * math.cos(math.radians(latitude)))


def test_old_template_opens_at_the_same_places():
    project = read_project(SAMPLES / "old_uav_scenario_1.json", ())
    scenario = project.scenario
    assert project.name == "Uav_Scenario_1"
    assert scenario.city == KYIV
    wing, plane = scenario.aircraft
    assert (wing.kind, wing.number, wing.name) == (Kind.WING, 1, None)
    assert (plane.kind, plane.number, plane.name) == (Kind.PLANE, 1, None)
    kyiv = Projection(*KYIV.center)
    for aircraft, x, z in ((wing, 2493.5, -59.4), (plane, 2338.748, -60.552)):
        found = kyiv.to_degrees(aircraft.start.x, aircraft.start.y)
        assert found == pytest.approx(old_degrees(x, z), abs=1e-6)  # до 10 см
    assert plane.start.x > wing.start.x  # літак був східніше: сцена не дзеркальна
    assert math.dist((wing.start.x, wing.start.y), (plane.start.x, plane.start.y)) == pytest.approx(154.76, rel=0.003)
    # БПЛА летів на схід, літак — назустріч, на захід
    assert (wing.start.course, plane.start.course) == pytest.approx((88.704, 277.776))
    assert (wing.start.altitude, plane.start.altitude) == (50, 60)
    assert (wing.speed, plane.speed) == pytest.approx((120 / 3.6, 180 / 3.6), abs=0.01)
    assert (wing.route, wing.at_end) == ((), AtEnd.AHEAD)


def old(**fields):
    one = {"id": "UAV #1", "type": "UAV", "position": [0, 50, 0], "rotation": [0, 0, 0], "speed": 120}
    return one | fields


def opened(*objects, kyiv=(), **fields):
    return read_text(json.dumps({"objects": objects, **fields}), kyiv).scenario


@pytest.mark.parametrize(
    ("rotation", "vector", "course"),
    [
        (0, None, 0),
        (90, None, 270),  # проти годинникової стрілки: 90 — це захід
        (-88.704, None, 88.704),
        (0, [-1, 0, 0], 90),  # x дивиться на захід, тому −1 — схід
        (270, [-1, 0, 0], 180),
        (450, [0, 0, 1], 270),
    ],
)
def test_old_course(rotation, vector, course):
    one = old(rotation=[0, rotation, 0]) | ({"move_vector": vector} if vector else {})
    assert opened(one).aircraft[0].start.course == pytest.approx(course)


def test_old_speed_fits_the_new_aircraft():
    slow, fast = opened(old(speed=5), old(id="Plane #1", type="Obstacle", speed=900)).aircraft
    assert (slow.speed, fast.speed) == (slow.limits.slowest, fast.limits.fastest)


def test_old_obstacles():
    cylinder, sphere = opened(
        old(id="Cylinder #1", type="CylinderModel", position=[100, 10, 200], radius=15, height=70),
        old(id="Башта", type="SphereModel", position=[-100, 30, 0], diameter=50),
    ).obstacles
    assert (cylinder.kind, cylinder.bottom, cylinder.top, cylinder.radius) == (ObstacleKind.CYLINDER, 10, 80, 15)
    assert (sphere.kind, sphere.bottom, sphere.top, sphere.radius) == (ObstacleKind.SPHERE, 30, 80, 25)
    assert sphere.x > cylinder.x
    assert (cylinder.name, sphere.name) == (None, "Башта")


def test_old_names_and_numbers():
    names = [("UAV #2", (2, None)), ("Мій дрон", (1, "Мій дрон")), ("UAV #02", (3, None)), ("UAV #0", (4, None))]
    aircraft = opened(*(old(id=name) for name, _ in names)).aircraft
    assert [(one.number, one.name) for one in aircraft] == [expected for _, expected in names]
    assert len({one.id for one in aircraft}) == 4


KYIV_DISTRICTS = tuple(
    District(id, name, (((0, 0), (1, 0), (1, 1)),))
    for id, name in (("relation/7", "Солом'янський район"), ("relation/8", "Печерський район"))
)


def test_old_district_heights_are_found_by_name():
    heights = {"Солом’янський район": 55, "Печерський район": 60, "Невідомий район": 70}
    assert opened(min_altitudes=heights, kyiv=KYIV_DISTRICTS).districts == {"relation/7": 55, "relation/8": 60}
    assert opened(kyiv=KYIV_DISTRICTS).districts == {"relation/7": 30, "relation/8": 45}  # такі були від початку


def test_lost_heights_are_in_the_log(caplog):
    opened(min_altitudes={"Печерський район": 90})
    assert "печерський район" in caplog.text


def test_old_control():
    assert opened(control="act").control is Control.ACT
    assert opened().control is Control.ADVISE


def test_projection():
    kyiv = Projection(50.4501, 30.5234)
    assert kyiv.metres == pytest.approx((71_030, 111_240), rel=0.001)  # градус довготи й широти на 50,45°
    assert kyiv.to_metres(50.4501, 30.5234) == (0, 0)
    x, y = kyiv.to_metres(50.5, 30.6)
    assert x > 0 and y > 0
    assert kyiv.to_degrees(x, y) == pytest.approx((50.5, 30.6))
