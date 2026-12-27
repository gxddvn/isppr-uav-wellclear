import gzip
import json
import math
import queue
import socket
from datetime import date

import numpy as np
import pytest
from openstreetmap import CENTER, TOWN, box, district, map_text, relation, service, way

from omyn.contract import OpenDemo
from omyn.core.world import Aircraft, City, Districts, Kind, Scenario
from omyn.core.world import Place as WorldPlace
from omyn.data import KYIV
from omyn.data.cities import Cancelled, Cities, CityError, CityProblem, Place, Progress, Services, Stage, search
from omyn.data.cities.city_map import drawn
from omyn.data.cities.overpass import elements, query
from omyn.data.cities.service import PIECE, Answer
from omyn.data.cities.shapes import Boundary, Shape, closed, parts_of
from omyn.data.demos import Demo
from omyn.data.geography import Projection
from omyn.data.project import Project, moved_to, read_project, read_text, write_project
from omyn.data.settings import Settings, read_settings
from omyn.desktop.city_thread import CityThread, Failed, Found, Loaded, Loading
from omyn.desktop.desk import Desk
from omyn.session import Session
from omyn.session.commands import Start

TODAY = date(2026, 12, 27)
PLACE = Place(City("relation/7", "Town", CENTER), region="Область, Країна", kind="town")
NOWHERE = "http://127.0.0.1:9/"  # тут ніхто не відповідає


def silent(progress):
    pass


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr("omyn.data.cities.service.REST_S", 0.01)
    with service() as server:
        server.body = map_text(TOWN)
        yield server


@pytest.fixture
def cities(tmp_path):
    return Cities(tmp_path / "cities", shipped=tmp_path / "shipped")


def layers(saved):
    """Те, що прочитає сторінка."""
    rows = gzip.decompress(saved.path.read_bytes()).decode().splitlines()
    return {row["layer"]: row["items"] for row in map(json.loads, rows[1:])}


def points(steps, step=0.1):
    x = y = 0
    found = []
    for dx, dy in zip(steps[::2], steps[1::2], strict=True):
        x, y = x + dx, y + dy
        found.append((x * step, y * step))
    return found


def near(line):
    return [pytest.approx(point, abs=0.11) for point in line]


# --- завантажити й відкрити ---
def test_city_is_loaded_once_and_opens_without_internet(server, cities):
    saved = cities.download(PLACE, Services(map=server.address), silent, TODAY)
    assert saved == cities.find("relation/7") == cities.all()[0]
    assert len(server.asked) == 1  # відкрити вдруге інтернет не потрібен
    info = saved.info
    assert info.city == City("relation/7", "Містечко", CENTER)
    assert (info.name_en, info.region, info.date) == ("Town", "Область, Країна", TODAY)
    assert not saved.shipped
    assert saved.megabytes == saved.path.stat().st_size / 1e6


def test_city_file_has_lines_and_contours_in_metres(server, cities):
    saved = cities.download(PLACE, Services(map=server.address), silent, TODAY)
    found = layers(saved)
    main, street = found["roads"]
    assert (main["kind"], main["name"], len(main["lines"])) == ("primary", "Головна", 2)
    assert points(main["lines"][0]) == near([(-900, 0), (0, 0), (900, 100)])
    assert street["kind"] == "residential"
    assert "name" not in street
    assert [item["kind"] for item in found["railways"]] == ["rail"]
    assert [item["name"] for item in found["rivers"]] == ["Річка"]
    assert len(found["buildings"]) == 1  # building=no — не будинок
    assert points(found["buildings"][0]["contours"][0]) == near([(100, 100), (120, 100), (120, 130), (100, 130)])
    assert [item["name"] for item in found["parks"]] == ["Сквер"]
    assert [len(item["contours"]) for item in found["water"]] == [2]  # озеро з островом
    assert len(found["forests"]) == 1


def test_city_file_names_openstreetmap(server, cities):
    saved = cities.download(PLACE, Services(map=server.address), silent, TODAY)
    about = json.loads(gzip.decompress(saved.path.read_bytes()).splitlines()[0])
    assert "OpenStreetMap" in about["source"]
    assert "ODbL" in about["license"]
    assert about["date"] == "2026-12-27"


def test_districts_of_a_city(server, cities):
    left, right = cities.download(PLACE, Services(map=server.address), silent, TODAY).info.districts
    assert (left.id, left.name, left.name_en) == ("relation/31", "Лівий", "Left")
    assert (right.id, right.name, right.name_en) == ("relation/32", "Правий", None)
    x, y = [-500, 500, -700, 2000], [500, 500, -100, 0]
    assert Districts((left, right)).at(x, y).tolist() == [0, 1, 1, -1]  # третя — у дірці лівого, це правий


def test_loading_again_keeps_the_center(server, cities):
    """Від центру пораховано всі збережені проєкти."""
    services = Services(map=server.address)
    cities.download(PLACE, services, silent, TODAY)
    moved = Place(City("relation/7", "Town", (50.01, 30.02)))
    assert cities.download(moved, services, silent, TODAY).info.city.center == CENTER


def test_village_without_a_border(server, cities):
    """Село, яке на карті є лише точкою: беремо коло навколо неї."""
    server.body = map_text([{"type": "node", "id": 5, "lat": 50.0, "lon": 30.0, "tags": {"name": "Село"}}, TOWN[1]])
    saved = cities.download(Place(City("node/5", "Село", CENTER), kind="village"), services(server), silent, TODAY)
    assert saved.info.districts == ()
    assert "around:2000,50.000000,30.000000" in server.asked[0]["data"][0]
    assert json.loads(gzip.decompress(saved.path.read_bytes()).splitlines()[0])["border"] == []


def services(server):
    return Services(search=server.address, map=server.address)


# --- відстані ---
def ellipsoid_distance(one, other):
    """Відстань на еліпсоїді, формула Ламберта. Рахує інакше, ніж програма, похибка до 10 м на тисячі кілометрів."""
    flattening = 1 / 298.257223563
    (lat1, lon1), (lat2, lon2) = (map(math.radians, place) for place in (one, other))
    lat1, lat2 = (math.atan((1 - flattening) * math.tan(lat)) for lat in (lat1, lat2))
    half = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    angle = 2 * math.asin(math.sqrt(half))
    p, q = (lat1 + lat2) / 2, (lat2 - lat1) / 2
    x = (angle - math.sin(angle)) * (math.sin(p) * math.cos(q) / math.cos(angle / 2)) ** 2
    y = (angle + math.sin(angle)) * (math.cos(p) * math.sin(q) / math.sin(angle / 2)) ** 2
    return 6_378_137 * (angle - flattening / 2 * (x + y))


@pytest.mark.parametrize("center", [(50.4501, 30.5234), (48.45, 24.55), (0.0, 10.0), (-33.9, 18.4), (64.1, -21.9)])
def test_distances_are_real(center):
    projection = Projection(*center)
    for dlat, dlon in ((0.01, 0), (0, 0.01), (0.05, 0.08), (-0.1, 0.1)):  # до 13 км
        place = (center[0] + dlat, center[1] + dlon)
        x, y = projection.to_metres(*place)
        assert math.hypot(x, y) == pytest.approx(ellipsoid_distance(center, place), rel=0.003)


# --- контури й райони ---
def test_contours_are_joined_from_pieces():
    pieces = [[(0, 0), (9, 0)], [(9, 9), (9, 0)], [(9, 9), (0, 9), (0, 0)]]
    (ring,) = closed(pieces)
    assert len(ring) == 4
    assert set(ring) == {(0, 0), (9, 0), (9, 9), (0, 9)}
    assert closed(pieces[:2]) == ()  # бракує шматка
    assert closed([[(0, 0), (5, 5), (0, 0)], [(1, 1)], []]) == ()
    assert len(closed([*pieces, box(20, 20, 30, 30)])) == 2


def boundary(id, level, *corners):
    return Boundary(id, id, None, level, Shape(closed([box(*corners)])))


CITY = Shape(closed([box(0, 0, 100, 100)]))
HALVES = [boundary("b", 9, 0, 0, 50, 100), boundary("a", 9, 50, 0, 100, 100)]
QUARTERS = [boundary(f"q{n}", 10, 25 * n, 0, 25 * n + 25, 100) for n in range(4)]


@pytest.mark.parametrize(
    ("own", "boundaries", "ids"),
    [
        (8, HALVES, ["a", "b"]),
        (8, QUARTERS + HALVES, ["a", "b"]),  # більші частини, а не дрібніші
        (9, QUARTERS + HALVES, ["q0", "q1", "q2", "q3"]),  # те саме, що й місто, не ділить його
        (None, HALVES, ["a", "b"]),
        (8, HALVES[:1], []),  # одна частина — це не поділ
        (8, [boundary("a", 9, 0, 0, 10, 100), boundary("b", 9, 10, 0, 20, 100)], []),  # два селища на околиці
        (8, [boundary("c", 9, 100, 0, 150, 100), boundary("d", 9, 0, 100, 100, 150)], []),  # сусіди
        (8, [boundary("e", 9, 0, 0, 100, 100), boundary("f", 9, -50, -50, 150, 150)], []),  # саме місто й область
        (8, [], []),
    ],
)
def test_districts_are_what_the_city_is_divided_into(own, boundaries, ids):
    assert [part.id for part in parts_of(CITY, own, boundaries)] == ids


def test_point_inside_is_not_in_a_hole_or_between_parts():
    ring = Shape(closed([box(0, 0, 100, 100)]), closed([box(10, 10, 90, 90)]))
    islands = Shape(closed([box(0, 0, 10, 10), box(0, 1000, 20, 1020)]))
    for shape in (ring, islands):
        assert shape.contains(*shape.point_inside())


# --- відповідь сервера ---
def test_query_names_the_place():
    text = query(PLACE)
    assert "rel(7)->.place" in text
    assert "map_to_area" in text
    assert "way(7)->.place" in query(Place(City("way/7", "Село", CENTER)))
    for id in ("", "relation/", "relation/7);out;", "../7", "relation/07"):  # номер міг прийти з чужого файлу
        with pytest.raises(CityError):
            query(Place(City(id, "Місто", CENTER)))


@pytest.mark.parametrize("size", [1, 7, 1000, PIECE])
def test_map_is_read_piece_by_piece(size, monkeypatch):
    monkeypatch.setattr("omyn.data.cities.service.PIECE", size)
    town = TOWN[:3] if size == 1 else TOWN
    assert list(elements(Answer(gzip.compress(map_text(town)), 1), silent)) == town


def test_plain_answer_is_asked_again(server, cities):
    """Нестиснута карта в кілька разів важча, а інший сервер за тією самою адресою може її стиснути."""
    server.plain_first = 1
    heard = []
    saved = cities.download(PLACE, services(server), heard.append, TODAY)
    assert saved.info.city == cities.find("relation/7").info.city
    assert len(server.asked) == 2
    loaded = max(progress.megabytes for progress in heard if progress.stage is Stage.LOAD)
    assert loaded < len(server.body) / 1e6 / 2  # важку відповідь не читали


def test_strict_download_never_takes_a_plain_answer(server, cities):
    server.packed = False
    heard = []
    with pytest.raises(CityError) as caught:
        cities.download(PLACE, services(server), heard.append, TODAY, strict=True)
    assert caught.value.problem is CityProblem.SERVICE_BUSY
    assert len(server.asked) == 3
    assert {progress.stage for progress in heard} == {Stage.ASK}


def test_busy_server_after_a_plain_answer_gets_another_try(server, cities):
    server.plain_first, server.busy_second = 1, True
    assert cities.download(PLACE, services(server), silent, TODAY)
    assert len(server.asked) == 3


def test_waiting_between_tries_can_be_cancelled(server, cities, monkeypatch):
    monkeypatch.setattr("omyn.data.cities.service.REST_S", 60)
    server.packed = False
    asked = []

    def watch(progress):
        asked.append(progress)
        if len(asked) > 3:
            raise Cancelled

    with pytest.raises(Cancelled):
        cities.download(PLACE, services(server), watch, TODAY)


@pytest.mark.parametrize("size", [100, PIECE])
def test_server_may_answer_with_plain_text(server, cities, monkeypatch, size):
    """Overpass робить так, хоч би що ми просили. Київ тоді важить понад 150 МБ, і це не привід відмовляти."""
    monkeypatch.setattr("omyn.data.cities.service.PIECE", size)
    usual = cities.download(PLACE, services(server), silent, TODAY).path.read_bytes()
    monkeypatch.setattr("omyn.data.cities.service.MOST_PACKED", len(server.body) // 2)
    server.packed = False
    heard = []
    assert cities.download(PLACE, services(server), heard.append, TODAY).path.read_bytes() == usual
    assert max(progress.megabytes for progress in heard if progress.stage is Stage.LOAD) == len(server.body) / 1e6


@pytest.mark.parametrize(
    ("limit", "packed"), [("MOST_PACKED", True), ("MOST_UNPACKED", True), ("MOST_UNPACKED", False)]
)
def test_too_big_city_is_refused(server, cities, monkeypatch, limit, packed):
    monkeypatch.setattr(f"omyn.data.cities.service.{limit}", 500)
    server.body, server.packed = map_text(TOWN), packed
    with pytest.raises(CityError) as caught:
        cities.download(PLACE, services(server), silent, TODAY)
    assert caught.value.problem is CityProblem.TOO_BIG


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        (b"<html>rate limited</html>", CityProblem.SERVICE_FAILED),
        (b"", CityProblem.SERVICE_FAILED),
        (map_text(TOWN)[:-300], CityProblem.SERVICE_FAILED),
        (map_text([]), CityProblem.NOT_FOUND),
        (map_text(TOWN[1:]), CityProblem.NOT_FOUND),  # перше — не саме місце
        (map_text(TOWN[:1]), CityProblem.TOO_LITTLE),
        (map_text(TOWN, 'runtime error: Query timed out in "query" at line 1 after 171 s.'), CityProblem.TOO_BIG),
        (map_text(TOWN, "runtime error: Query run out of memory using about 1024 MB."), CityProblem.TOO_BIG),
        (map_text(TOWN, "runtime error: open64: 2"), CityProblem.SERVICE_FAILED),
    ],
)
def test_bad_answer_is_explained(server, cities, body, problem):
    server.body = body
    with pytest.raises(CityError) as caught:
        cities.download(PLACE, services(server), silent, TODAY)
    assert caught.value.problem is problem
    assert cities.all() == ()


@pytest.mark.parametrize(
    ("status", "problem"),
    [
        (429, CityProblem.SERVICE_BUSY),
        (504, CityProblem.SERVICE_BUSY),
        (400, CityProblem.SERVICE_FAILED),
        (500, CityProblem.SERVICE_FAILED),
    ],
)
def test_error_of_the_service_is_explained(server, status, problem):
    server.status = status
    with pytest.raises(CityError) as caught:
        search("Містечко", services(server), silent)
    assert caught.value.problem is problem


def test_no_internet(cities, server):
    cities.download(PLACE, services(server), silent, TODAY)
    before = cities.all()
    for work in (
        lambda: search("Містечко", Services(search=NOWHERE), silent),
        lambda: cities.download(PLACE, Services(map=NOWHERE), silent, TODAY),
    ):
        with pytest.raises(CityError) as caught:
            work()
        assert caught.value.problem is CityProblem.NO_INTERNET
    assert cities.all() == before  # завантажене лишилося


def test_cut_connection(server, cities):
    server.cut = True
    with pytest.raises(CityError) as caught:
        cities.download(PLACE, services(server), silent, TODAY)
    assert caught.value.problem is CityProblem.SERVICE_FAILED


def test_silent_server(monkeypatch, server):
    monkeypatch.setattr("omyn.data.cities.service.ANSWER_S", 0.1)
    server.hold.clear()
    with pytest.raises(CityError) as caught:
        search("Містечко", services(server), silent)
    assert caught.value.problem is CityProblem.SERVICE_BUSY


def test_only_web_addresses(tmp_path):
    secret = tmp_path / "map.json"
    secret.write_bytes(map_text(TOWN))
    with pytest.raises(CityError):
        search("Містечко", Services(search=secret.as_uri()), silent)


def test_services_learn_nothing_about_the_person(server):
    server.body = b'{"features": []}'
    search("Містечко", services(server), silent)
    (headers,) = server.headers
    assert headers["User-Agent"] == "drone-flight-simulator/1.0"
    assert set(headers) == {"Host", "User-Agent", "Accept-Encoding", "Connection"}
    assert socket.gethostname() not in str(headers)


# --- пошук ---
def feature(**about):
    about = {"osm_type": "R", "osm_id": 7, "osm_key": "place", "osm_value": "town", "name": "Містечко"} | about
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [30.0, 50.0]}, "properties": about}


def test_search(server):
    server.body = json.dumps(
        {
            "features": [
                feature(county="Район", state="Область", country="Україна"),
                feature(county="Район", state="Область", country="Україна"),  # те саме ще раз
                feature(osm_type="N", osm_id=8, osm_value="village", state="Містечко", country="Україна"),
                feature(osm_id=9, osm_value="state"),  # область не завантажуємо
                feature(osm_id=10, name=None),
            ]
        }
    ).encode()
    assert search("  Містечко ", services(server), silent) == (
        Place(City("relation/7", "Містечко", (50.0, 30.0)), "Район, Область, Україна", "town"),
        Place(City("node/8", "Містечко", (50.0, 30.0)), "Україна", "village"),
    )
    assert server.asked[0]["q"] == ["Містечко"]
    assert server.asked[0]["lang"] == ["default"]
    search("Містечко", services(server), silent, language="en")
    assert server.asked[1]["lang"] == ["en"]


def test_nothing_is_found(server):
    server.body = b'{"features": []}'
    assert search("Абвгґд", services(server), silent) == ()
    assert search(" Аб ", services(server), silent) == ()
    assert len(server.asked) == 1  # про дві літери сервіс не питаємо


@pytest.mark.parametrize("body", [b"{", b"[]", b'{"features": [5]}', b'{"features": [{"properties": {}}]}'])
def test_strange_answer_of_search(server, body):
    server.body = body
    with pytest.raises(CityError) as caught:
        search("Містечко", services(server), silent)
    assert caught.value.problem is CityProblem.SERVICE_FAILED


# --- міста на диску ---
def put(folder, id, name):
    folder.mkdir(exist_ok=True)
    town = relation(int(id.split("/")[1]), ("outer", box(-9, -9, 9, 9)), name=name)
    content = drawn(Place(City(id, name, CENTER)), [town, TOWN[1]], TODAY)
    path = folder / f"{id.replace('/', '-')}.city.gz"
    path.write_bytes(content)
    return path


def test_list_of_cities(cities, tmp_path):
    put(tmp_path / "shipped", "relation/3", "Київ")
    for id, name in (("relation/2", "Яремче"), ("relation/1", "Буча")):
        put(tmp_path / "cities", id, name)
    assert [(one.info.city.name, one.shipped) for one in cities.all()] == [
        ("Київ", True),
        ("Буча", False),
        ("Яремче", False),
    ]
    cities.remove("relation/2")
    cities.remove("relation/3")  # іде з програмою
    cities.remove("../shipped/relation-3")
    assert [one.info.city.name for one in cities.all()] == ["Київ", "Буча"]


def test_newer_copy_of_a_shipped_city(cities, tmp_path):
    put(tmp_path / "shipped", "relation/3", "Київ")
    newer = put(tmp_path / "cities", "relation/3", "Київ")
    assert cities.find("relation/3").path == newer
    (city,) = cities.all()
    assert (city.path, city.shipped) == (newer, True)


def test_spoiled_city_file_never_breaks_the_program(cities, tmp_path):
    path = put(tmp_path / "cities", "relation/3", "Київ")
    whole = path.read_bytes()
    for at in range(len(whole)):
        path.write_bytes(whole[:at] + bytes([whole[at] ^ 0x55]) + whole[at + 1 :])
        assert len(cities.all()) <= 1  # або прочитали, або пропустили


@pytest.mark.parametrize("content", [b"", b"abc", gzip.compress(b"{}"), "half"])
def test_broken_city_file_is_skipped(cities, tmp_path, content):
    path = put(tmp_path / "cities", "relation/3", "Київ")
    path.write_bytes(path.read_bytes()[:60] if content == "half" else content)
    assert cities.all() == ()
    assert cities.find("relation/3") is None


def test_strange_id_is_not_a_file(cities, tmp_path):
    put(tmp_path / "cities", "relation/3", "Київ")
    for id in ("../cities/relation/3", "relation-3", "", "relation/3\n"):
        assert cities.find(id) is None


def test_no_place_on_the_disk(server, cities, tmp_path):
    (tmp_path / "cities").write_text("це файл, а не тека")
    with pytest.raises(CityError) as caught:
        cities.download(PLACE, services(server), silent, TODAY)
    assert caught.value.problem is CityProblem.CANNOT_WRITE


# --- у фоні ---
@pytest.fixture
def news():
    return queue.Queue()


def test_loading_in_the_background(server, cities, news):
    CityThread(cities, services(server), news.put).download(PLACE)
    told = [news.get(timeout=5)]
    while isinstance(told[-1], Loading):
        told.append(news.get(timeout=5))
    assert told[-1] == Loaded(cities.find("relation/7"))
    stages = [one.progress.stage for one in told[:-1]]
    assert stages == sorted(stages, key=list(Stage).index)
    assert set(stages) == set(Stage)
    assert told[-2].progress.share == 1


@pytest.mark.parametrize(("known", "around", "region"), [(8, 10_000, "Область, Україна"), (9, 2_000, "")])
def test_city_of_a_foreign_project_is_recognised(server, cities, news, known, around, region):
    """У проєкті є лише номер і назва, а межі в міста немає: скільки брати навколо, підкаже пошук."""
    found = feature(osm_type="N", osm_id=known, osm_value="city", state="Область", country="Україна")
    server.found = json.dumps({"features": [found]}).encode()
    server.body = map_text([{"type": "node", "id": 8, "lat": 50.0, "lon": 30.0, "tags": {"name": "Містечко"}}, TOWN[1]])
    here = City("node/8", "Містечко", (50.01, 30.01))  # центр міг бути й іншим: від нього пораховано сцену
    CityThread(cities, services(server), news.put).download(Place(here))
    told = [news.get(timeout=5)]
    while isinstance(told[-1], Loading):
        told.append(news.get(timeout=5))
    assert f"around:{around},50.01" in server.asked[-1]["data"][0]
    assert (cities.find("node/8").info.city, cities.find("node/8").info.region) == (here, region)


def test_cancelled_loading_is_silent(server, cities, news):
    thread = CityThread(cities, services(server), news.put)
    server.hold.clear()
    thread.download(PLACE)
    assert news.get(timeout=5).progress == Progress(Stage.ASK)
    thread.cancel()
    server.hold.set()
    with pytest.raises(queue.Empty):
        news.get(timeout=0.3)
    assert cities.all() == ()
    thread.download(PLACE)  # і далі все працює
    assert news.get(timeout=5).progress == Progress(Stage.ASK)


def test_cancelling_while_preparing(server, cities):
    def watch(progress):
        if progress.stage is Stage.PREPARE:
            raise Cancelled

    with pytest.raises(Cancelled):
        cities.download(PLACE, services(server), watch, TODAY)
    assert cities.all() == ()


def test_only_the_last_search_answers(server, cities, news):
    server.body = json.dumps({"features": [feature()]}).encode()
    thread = CityThread(cities, services(server), news.put)
    server.hold.clear()
    thread.search("Міст")
    thread.search("Містечко")
    server.hold.set()
    found = news.get(timeout=5)
    assert isinstance(found, Found)
    assert (found.text, len(found.places)) == ("Містечко", 1)
    with pytest.raises(queue.Empty):
        news.get(timeout=0.2)


def test_failure_in_the_background(cities, news):
    thread = CityThread(cities, Services(search=NOWHERE, map=NOWHERE), news.put)
    thread.search("Містечко")
    assert news.get(timeout=5) == Failed("Містечко", CityProblem.NO_INTERNET)
    thread.download(PLACE)
    assert isinstance(news.get(timeout=5), Loading)
    assert news.get(timeout=5) == Failed(PLACE, CityProblem.NO_INTERNET)


# --- адреси сервісів ---
def test_addresses_are_in_settings(tmp_path):
    assert read_settings(tmp_path) == Settings()
    path = tmp_path / "settings.json"
    path.write_text('{"services": {"map": "https://example.org/map"}}', encoding="utf-8")
    assert read_settings(tmp_path).services == Services(map="https://example.org/map")
    path.write_text("{", encoding="utf-8")
    assert read_settings(tmp_path) == Settings()


def test_sample_town_is_the_right_size():
    assert Projection(*CENTER).metres == pytest.approx((71_695.7, 111_229.1), abs=0.1)
    assert way(1, (0, 0))["geometry"] == [{"lat": 50.0, "lon": 30.0}]
    assert district(1, "Р", 0, 0, 1, 1)["tags"]["admin_level"] == "9"


def test_project_in_another_city_opens_without_internet(server, cities, tmp_path):
    """Місто колись завантажили. Тепер інтернету немає, а проєкт із ним відкривається разом із районами."""
    info = cities.download(PLACE, services(server), silent, TODAY).info
    drone = Aircraft("a1", Kind.QUADCOPTER, 1, WorldPlace(-500, 500, 60, 90), speed=10)
    path = tmp_path / "Містечко.json"
    write_project(path, Project("Містечко", Scenario((drone,), city=info.city, districts={"relation/31": 70})))

    scenario = read_project(path, ()).scenario
    saved = cities.find(scenario.city.id)
    session = Session(moved_to(saved.info.city, scenario), Districts(saved.info.districts))
    session.execute(Start())
    for _ in range(200):
        session.advance()
    assert session.frame().aircraft[0].altitude == pytest.approx(75, abs=0.5)  # район «Лівий» вимагає 70 і 5 запасу
    assert len(server.asked) == 1


# --- Київ, який іде разом із програмою ---
def test_program_starts_in_kyiv_without_internet(tmp_path, monkeypatch):
    def no_network(*_):
        raise OSError("мережі немає")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    cities = Cities(tmp_path / "cities")
    [kyiv] = cities.all()
    assert (kyiv.info.city, kyiv.shipped, kyiv.info.name_en) == (KYIV, True, "Kyiv")
    assert kyiv.megabytes < 10
    desk = Desk(Session(Scenario()), cities, tmp_path)
    [project, *_] = desk.execute(OpenDemo(Demo.HEAD_ON))
    assert len(project.districts) == 10
    desk.session.execute(Start())
    desk.session.advance()


def test_real_places_of_kyiv_are_where_they_should_be(tmp_path):
    """Відстані незалежно від карти: довжина моста Патона — 1543 м, а район цих місць відомий."""
    kyiv = Cities(tmp_path).find(KYIV.id)
    bridge = [line for road in layers(kyiv)["roads"] if road.get("name") == "міст Патона" for line in road["lines"]]
    ends = [point for line in bridge for point in points(line)]
    assert max(math.dist(a, b) for a in ends for b in ends) == pytest.approx(1543, abs=20)

    districts, projection = Districts(kyiv.info.districts), Projection(*KYIV.center)
    for latitude, longitude, name in (
        (50.4346, 30.5572, "Печерський район"),  # Лавра
        (50.5015, 30.4982, "Оболонський район"),  # метро «Оболонь»
        (50.5130, 30.6020, "Деснянський район"),  # Троєщина
        (50.3981, 30.6340, "Дарницький район"),  # Позняки
        (50.3880, 30.5040, "Голосіївський район"),  # Голосіївський парк
    ):
        x, y = projection.to_metres(latitude, longitude)
        assert districts.all[districts.at(np.array([x]), np.array([y]))[0]].name == name


def test_old_heights_find_their_districts(tmp_path):
    """У файлах старої програми райони записано за назвою."""
    kyiv = Cities(tmp_path).find(KYIV.id).info.districts
    scenario = read_text('{"objects": []}', kyiv).scenario
    names = {district.id: district.name for district in kyiv}
    assert len(scenario.districts) == 10
    assert {names[id]: height for id, height in scenario.districts.items()}["Печерський район"] == 45
