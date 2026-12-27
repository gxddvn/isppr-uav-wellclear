"""Налаштування й карти міст, як їх просить сторінка."""

import json
import tomllib
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from openstreetmap import CENTER, TOWN

from omyn.contract import (
    CancelDownload,
    ChangeSettings,
    DeskRefusal,
    DownloadCity,
    Leave,
    NewScene,
    OpenDemo,
    OpenFile,
    OpenOutside,
    Outside,
    RemoveCity,
    SaveFile,
)
from omyn.contract.samples import two_drones
from omyn.core.world import City, Control, Kind, Scenario
from omyn.data import KYIV
from omyn.data.cities import Cities, CityProblem, Place, Progress, Stage
from omyn.data.cities.city_map import drawn
from omyn.data.demos import DEMOS, Demo
from omyn.data.project import ProjectProblem, read_project
from omyn.data.settings import Language, Theme, language_of
from omyn.desktop.about import LICENSES, VERSION, address
from omyn.desktop.city_thread import CityThread, Failed, Found, Loaded, Loading
from omyn.desktop.desk import CloseWindow, Desk, DeskRefused, NeedFile, ShowOutside
from omyn.session import Session
from omyn.session.commands import AddAircraft, Start

OLD = Path(__file__).parent / "projects" / "old_uav_scenario_1.json"
PROJECT = Path(__file__).parents[1] / "pyproject.toml"
SMALL = City("relation/7", "Містечко", CENTER)


@pytest.fixture
def cities(tmp_path):
    """Київ із програмою і одне завантажене місто."""
    folder = tmp_path / "cities"
    folder.mkdir()
    (folder / "relation-7.city.gz").write_bytes(drawn(Place(SMALL, "Область"), TOWN, date(2026, 12, 27)))
    return Cities(folder)


def open_desk(cities, tmp_path, city=KYIV, system=Language.UK) -> Desk:
    return Desk(Session(Scenario(city=city)), cities, tmp_path, system)


def heard(updates, type):
    """Повідомлення цього виду, воно має бути одне."""
    [found] = [one for one in updates if one.type == type]
    return found


# --- налаштування ---
def test_choice_is_kept_after_restart(cities, tmp_path):
    desk = open_desk(cities, tmp_path)
    for change in (
        ChangeSettings(language=Language.EN),
        ChangeSettings(theme=Theme.BLUE),
        ChangeSettings(control=Control.ACT),
    ):
        [told] = desk.execute(change)
    again = heard(open_desk(cities, tmp_path).everything(), "settings")
    assert again == told
    assert (told.language, told.theme, told.control) == (Language.EN, Theme.BLUE, Control.ACT)
    assert "services" not in (tmp_path / "settings.json").read_text()  # нова версія може мати інші адреси


def test_language_of_the_system_until_another_is_chosen(cities, tmp_path):
    def language(system):
        return heard(open_desk(cities, tmp_path, system=system).everything(), "settings").language

    assert language(Language.EN) is Language.EN
    open_desk(cities, tmp_path, system=Language.EN).execute(ChangeSettings(theme=Theme.BLUE))
    assert language(Language.UK) is Language.UK  # мови не вибирали


@pytest.mark.parametrize(
    ("system", "language"),
    [(["uk-UA", "en-US"], "uk"), (["uk"], "uk"), (["pl-PL", "uk-UA"], "en"), (["en-GB"], "en"), ([], "en")],
)
def test_first_language(system, language):
    assert language_of(system) == language


def test_addresses_of_services_survive_a_change(cities, tmp_path):
    """Їх вписують у файл руками, і програма не має їх загубити."""
    path = tmp_path / "settings.json"
    path.write_text('{"services": {"map": "https://example.org/map"}}', encoding="utf-8")
    open_desk(cities, tmp_path).execute(ChangeSettings(theme=Theme.BLUE))
    written = json.loads(path.read_text(encoding="utf-8"))
    assert written["services"]["map"] == "https://example.org/map" and written["theme"] == "blue"


def test_settings_that_cannot_be_written_do_not_change(cities, tmp_path):
    desk = open_desk(cities, tmp_path / "немає такої теки")
    before = desk.everything()
    with pytest.raises(DeskRefused) as refused:
        desk.execute(ChangeSettings(theme=Theme.BLUE))
    assert refused.value.reason is ProjectProblem.CANNOT_WRITE
    assert desk.everything() == before


# --- карти міст ---
def test_cities_and_their_size(cities, tmp_path):
    kyiv, small = heard(open_desk(cities, tmp_path).everything(), "cities").cities
    assert (kyiv.name, kyiv.name_en, kyiv.shipped) == ("Київ", "Kyiv", True) and kyiv.megabytes > 1
    assert (small.name, small.name_en, small.region, small.shipped) == ("Містечко", "Town", "Область", False)


def test_downloaded_city_can_be_removed(cities, tmp_path):
    [now] = open_desk(cities, tmp_path).execute(RemoveCity("relation/7"))
    assert [city.id for city in now.cities] == [KYIV.id] == [city.info.city.id for city in cities.all()]


def test_map_under_the_scene_stays(cities, tmp_path):
    with pytest.raises(DeskRefused) as refused:
        open_desk(cities, tmp_path, city=SMALL).execute(RemoveCity("relation/7"))
    assert refused.value.reason is DeskRefusal.CITY_IN_USE
    assert cities.find("relation/7")


def test_open_scene_does_not_need_the_settings(cities, tmp_path):
    session = Session(two_drones())
    Desk(session, cities, tmp_path).everything()
    assert session.scenario == two_drones()


# --- готові сценарії ---
@pytest.mark.parametrize("demo", Demo)
def test_demo_opens_in_kyiv(cities, tmp_path, demo):
    desk = open_desk(cities, tmp_path, city=SMALL)
    desk.execute(ChangeSettings(control=Control.ACT))
    updates = desk.execute(OpenDemo(demo))
    project = heard(updates, "project")
    assert (project.demo, project.name, len(project.districts)) == (demo, None, 10)
    assert desk.session.scenario == replace(DEMOS[demo], control=Control.ACT)
    assert not desk.session.unsaved


def test_demo_asks_about_unsaved_work_and_becomes_a_project(cities, tmp_path):
    desk = edited_desk(cities, tmp_path)
    with pytest.raises(DeskRefused, match="unsaved"):
        desk.execute(OpenDemo(Demo.TOWER))
    desk.execute(OpenDemo(Demo.TOWER, lose=True))
    saved = desk.execute(SaveFile()).then(tmp_path / "Моя вежа.omyn")
    assert (heard(saved, "project").name, heard(saved, "project").demo) == ("Моя вежа", None)
    assert heard(desk.execute(NewScene()), "project").demo is None


# --- файли проєктів ---
def edited_desk(cities, tmp_path, city=KYIV) -> Desk:
    desk = open_desk(cities, tmp_path, city)
    desk.session.execute(AddAircraft(Kind.FPV, 10, 20))
    return desk


def test_saved_scene_opens_the_same(cities, tmp_path):
    desk, path = edited_desk(cities, tmp_path), tmp_path / "Над Подолом.omyn"
    asked = desk.execute(SaveFile())
    assert isinstance(asked, NeedFile) and asked.saving and asked.suggested.name == "Київ.omyn"
    told = asked.then(path)
    assert heard(told, "project").name == "Над Подолом" and not heard(told, "scene").unsaved

    desk.session.execute(AddAircraft(Kind.PLANE, 0, 0))
    saved = desk.session.scenario
    assert not heard(desk.execute(SaveFile()), "scene").unsaved  # тепер файл відомий, удруге не питаємо
    desk.execute(NewScene())
    asked = desk.execute(OpenFile())
    assert isinstance(asked, NeedFile) and not asked.saving
    told = asked.then(path)
    assert heard(told, "scene").scenario == saved and heard(told, "project").name == "Над Подолом"


def test_every_scene_has_its_own_number(cities, tmp_path):
    """За ним сторінка бачить, що це інша сцена, навіть коли в ній те саме."""
    desk = open_desk(cities, tmp_path)
    numbers = [heard(desk.everything(), "project").scene]
    numbers += [heard(desk.execute(NewScene()), "project").scene for _ in range(2)]
    assert numbers == [0, 1, 2]


@pytest.mark.parametrize("command", [NewScene, OpenFile, Leave])
def test_unsaved_work_is_never_lost_silently(cities, tmp_path, command):
    desk = edited_desk(cities, tmp_path)
    before = desk.session.scenario
    with pytest.raises(DeskRefused) as refused:
        desk.execute(command())
    assert refused.value.reason is DeskRefusal.UNSAVED and desk.session.scenario == before
    desk.execute(command(lose=True))  # людина відповіла: не зберігати
    desk.session.saved()
    desk.execute(command())  # усе як у файлі, питати нема про що


def test_new_scene_takes_the_city_and_the_chosen_control(cities, tmp_path):
    desk = open_desk(cities, tmp_path, city=SMALL)
    desk.execute(ChangeSettings(control=Control.ACT))
    desk.session.execute(Start())
    told = desk.execute(NewScene())
    scenario = heard(told, "scene").scenario
    assert (scenario.city, scenario.control, scenario.aircraft) == (SMALL, Control.ACT, ())
    assert heard(told, "frame").state == "stopped"


def test_leaving_closes_the_window(cities, tmp_path):
    assert isinstance(open_desk(cities, tmp_path).execute(Leave()), CloseWindow)


def test_wrong_file_leaves_the_scene_alone(cities, tmp_path):
    desk = edited_desk(cities, tmp_path)
    before = desk.everything()
    (tmp_path / "нотатки.json").write_text("[]", encoding="utf-8")
    for name, problem in (
        ("немає.omyn", ProjectProblem.CANNOT_READ),
        ("нотатки.json", ProjectProblem.NOT_A_PROJECT),
    ):
        with pytest.raises(DeskRefused) as refused:
            desk.execute(OpenFile(lose=True)).then(tmp_path / name)
        assert refused.value.reason is problem
    with pytest.raises(DeskRefused) as refused:
        desk.execute(SaveFile()).then(tmp_path / "немає такої теки" / "сцена.omyn")
    assert refused.value.reason is ProjectProblem.CANNOT_WRITE
    assert desk.everything() == before


def test_file_of_the_old_program_is_not_overwritten(cities, tmp_path):
    old = tmp_path / "Стара сцена.json"
    old.write_text(OLD.read_text(encoding="utf-8"), encoding="utf-8")
    desk = open_desk(cities, tmp_path)
    assert heard(desk.execute(OpenFile()).then(old), "project").name == "Стара сцена"
    asked = desk.execute(SaveFile())
    assert isinstance(asked, NeedFile) and asked.suggested == tmp_path / "Стара сцена.omyn"


def test_districts_come_with_the_city(cities, tmp_path):
    """Їм задають висоту на сторінці, а межі лишаються в програмі."""
    desk = open_desk(cities, tmp_path)
    kyiv = heard(desk.everything(), "project").districts
    assert "Подільський район" in [one.name for one in kyiv]


def test_city_that_is_not_here_opens_without_a_map(cities, tmp_path):
    path = tmp_path / "сцена.omyn"
    desk = edited_desk(cities, tmp_path, city=SMALL)
    desk.execute(SaveFile()).then(path)
    scenario = read_project(path, ()).scenario
    cities.remove(SMALL.id)
    told = open_desk(cities, tmp_path).execute(OpenFile()).then(path)
    assert heard(told, "scene").scenario == scenario and heard(told, "project").districts == ()


# --- міста з інтернету ---
FOUND = Place(City("relation/8", "Село", CENTER), "Область")


def test_news_of_a_cancelled_download_is_ignored(cities, tmp_path, monkeypatch):
    """Людина натиснула «Скасувати», а новина про завантаження вже була в дорозі."""
    monkeypatch.setattr(CityThread, "download", lambda *_: None)
    desk = open_desk(cities, tmp_path)
    [told] = desk.hear(Found("Село", (FOUND,)))
    assert [(one.id, one.region) for one in told.places] == [("relation/8", "Область")]
    loading = Loading(FOUND, Progress(Stage.LOAD, 1.26))
    desk.execute(DownloadCity("relation/8"))
    assert heard(desk.hear(loading), "download").megabytes == 1.3
    desk.execute(CancelDownload())
    assert desk.hear(loading) == []
    assert desk.hear(Failed(FOUND, CityProblem.NO_INTERNET)) == []
    [cities_now] = desk.hear(Loaded(cities.find(SMALL.id)))  # карта вже лежить на диску, тож у списку вона є
    assert cities_now.type == "cities"


def test_new_scene_in_another_city_asks_about_unsaved_work(cities, tmp_path):
    desk = open_desk(cities, tmp_path)
    desk.session.execute(AddAircraft(Kind.QUADCOPTER, 0, 0))
    with pytest.raises(DeskRefused, match="unsaved"):
        desk.execute(NewScene(city=SMALL.id))
    with pytest.raises(DeskRefused, match="no_such_city"):
        desk.execute(NewScene(city="relation/99", lose=True))
    assert desk.session.scenario.aircraft
    updates = desk.execute(NewScene(city=SMALL.id, lose=True))
    assert (desk.session.scenario.city, desk.session.scenario.aircraft) == (SMALL, ())
    assert len(heard(updates, "project").districts) == 2


def test_failed_download_can_be_asked_again_after_another_search(cities, tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(CityThread, "download", lambda _, place: asked.append(place))
    desk = open_desk(cities, tmp_path)
    desk.hear(Found("Село", (FOUND,)))
    desk.execute(DownloadCity("relation/8"))
    desk.hear(Found("Інше", ()))
    desk.hear(Failed(FOUND, CityProblem.NO_INTERNET))
    desk.execute(DownloadCity("relation/8"))
    assert asked == [FOUND, FOUND]


def test_map_of_the_open_scene_keeps_its_centre(cities, tmp_path, monkeypatch):
    """Центр на OpenStreetMap могли посунути, а координати сцени пораховано від старого."""
    asked = []
    monkeypatch.setattr(CityThread, "download", lambda _, place: asked.append(place))
    here = City("relation/8", "Село", (50.1, 30.1))
    desk = open_desk(cities, tmp_path, city=here)
    desk.execute(DownloadCity("relation/8"))
    desk.hear(Found("Село", (FOUND,)))
    desk.execute(DownloadCity("relation/8"))
    assert asked == [Place(here), Place(here, "Область")]


# --- про програму ---
def test_licenses_and_code_open_outside_the_window(cities, tmp_path):
    assert open_desk(cities, tmp_path).execute(OpenOutside(Outside.LICENSES)) == ShowOutside(Outside.LICENSES)
    assert address(Outside.LICENSES).startswith("file:///") and LICENSES.is_dir()
    assert address(Outside.CODE) == tomllib.loads(PROJECT.read_text(encoding="utf-8"))["project"]["urls"]["Homepage"]


def test_version_is_the_one_of_the_project():
    assert tomllib.loads(PROJECT.read_text(encoding="utf-8"))["project"]["version"] == VERSION
