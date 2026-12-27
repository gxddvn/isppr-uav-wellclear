"""Налаштування й карти міст, як їх просить сторінка."""

import json
from datetime import date

import pytest
from openstreetmap import CENTER, TOWN

from omyn.contract import ChangeSettings, DeskRefusal, RemoveCity
from omyn.core.world import City, Control, Scenario
from omyn.data import KYIV, first_scenario
from omyn.data.cities import Cities, Place
from omyn.data.cities.city_map import drawn
from omyn.data.settings import Language, Theme, language_of
from omyn.desktop.desk import Desk, DeskRefused
from omyn.session import Session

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


# --- налаштування ---
def test_choice_is_kept_after_restart(cities, tmp_path):
    desk = open_desk(cities, tmp_path)
    for change in (
        ChangeSettings(language=Language.EN),
        ChangeSettings(theme=Theme.BLUE),
        ChangeSettings(control=Control.ACT),
    ):
        [told] = desk.execute(change)
    again, _ = open_desk(cities, tmp_path).everything()
    assert again == told
    assert (told.language, told.theme, told.control) == (Language.EN, Theme.BLUE, Control.ACT)


def test_language_of_the_system_until_another_is_chosen(cities, tmp_path):
    assert open_desk(cities, tmp_path, system=Language.EN).everything()[0].language is Language.EN
    open_desk(cities, tmp_path, system=Language.EN).execute(ChangeSettings(theme=Theme.BLUE))
    assert open_desk(cities, tmp_path, system=Language.UK).everything()[0].language is Language.UK  # мови не вибирали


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
    assert refused.value.reason is DeskRefusal.CANNOT_WRITE
    assert desk.everything() == before


# --- карти міст ---
def test_cities_and_their_size(cities, tmp_path):
    _, now = open_desk(cities, tmp_path).everything()
    kyiv, small = now.cities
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


def test_first_scene_does_not_need_the_settings(cities, tmp_path):
    session = Session(first_scenario())
    Desk(session, cities, tmp_path).everything()
    assert session.scenario == first_scenario()
