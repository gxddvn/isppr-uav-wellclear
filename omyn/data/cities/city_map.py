"""
Файл міста: лінії й контури в метрах, які малює сцена, і райони, які знає ядро.

Це стиснутий gzip текст. Перший рядок — про саме місто, його читаємо, коли показуємо список міст. Далі по рядку на шар:

    {"layer": "roads", "items": [{"kind": "primary", "name": "Хрещатик", "lines": [[…], […]]}, …]}
    {"layer": "buildings", "items": [{"contours": [[…]]}, …]}

Лінія — це x та y першої точки, а далі зсув кожної наступної, у кроках по 10 см: [x, y, dx, dy, dx, dy, …]. Контур такий
самий, остання точка з'єднується з першою. У об'єкта може бути кілька контурів: точка всередині, коли навколо неї їх
непарна кількість.
"""

import gzip
import json
import zlib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import TypeAdapter

from omyn.core.world import City, District
from omyn.data.cities.overpass import ROADS
from omyn.data.cities.problems import CityError, CityProblem
from omyn.data.cities.search import Place
from omyn.data.cities.shapes import Boundary, Line, Ring, Shape, closed, parts_of
from omyn.data.geography import Projection

VERSION: Final = 1
STEP = 0.1  # метри
SOURCE = "© OpenStreetMap contributors"
LICENSE = "ODbL 1.0, https://www.openstreetmap.org/copyright"
PACKED = 6  # ступінь стиснення: 9 удвічі довше, а файл менший на відсоток

Item = dict[str, Any]


@dataclass(frozen=True, slots=True, kw_only=True)
class _District:
    id: str
    name: str
    name_en: str | None = None
    contours: tuple[tuple[int, ...], ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class _About:
    """Перший рядок файлу."""

    format: Literal["omyn-city"] = "omyn-city"
    version: Literal[1] = VERSION
    city: City
    name_en: str | None = None
    region: str = ""
    date: date
    source: str = SOURCE
    license: str = LICENSE
    step: float = STEP
    border: tuple[tuple[int, ...], ...] = ()  # порожньо — межі на карті немає, узято коло навколо точки
    districts: tuple[_District, ...] = ()


ABOUT: TypeAdapter[_About] = TypeAdapter(_About)


@dataclass(frozen=True, slots=True)
class CityInfo:
    """Усе про завантажене місто, крім самих доріг і будинків."""

    city: City
    name_en: str | None
    region: str
    date: date  # коли завантажено
    districts: tuple[District, ...]


def read_info(path: Path) -> CityInfo:
    """Кидає OSError або ValueError, якщо файл зламано."""
    try:
        with gzip.open(path, "rb") as file:
            about = ABOUT.validate_json(file.readline())
    except (EOFError, zlib.error) as error:
        raise ValueError("файл обірвано або зіпсовано") from error
    districts = tuple(
        District(one.id, one.name, tuple(_metres(ring, about.step) for ring in one.contours), one.name_en)
        for one in about.districts
    )
    return CityInfo(about.city, about.name_en, about.region, about.date, districts)


def drawn(place: Place, elements: Iterable[dict[str, Any]], today: date) -> bytes:
    """Файл міста з об'єктів OpenStreetMap. Перший об'єкт — саме місце."""
    drawing = _Drawing(place)
    for element in elements:
        drawing.add(element)
    return drawing.file(today)


class _Drawing:
    def __init__(self, place: Place) -> None:
        self._place = place
        projection = Projection(*place.city.center)
        self._latitude, self._longitude = place.city.center
        self._east, self._north = (metres / STEP for metres in projection.metres)
        self._tags: dict[str, str] | None = None  # самого міста; None — його ще не було
        self._border: Shape | None = None
        self._boundaries: list[Boundary] = []
        self._lines: dict[str, dict[tuple[str, str | None], list[Line]]] = {
            layer: defaultdict(list) for layer in ("roads", "railways", "rivers")
        }
        self._areas: dict[str, list[Item]] = {"water": [], "forests": [], "parks": [], "buildings": []}

    def add(self, element: dict[str, Any]) -> None:
        tags = element.get("tags", {})
        if self._tags is None:
            if _id(element) != self._place.city.id:
                raise CityError(CityProblem.NOT_FOUND)
            self._tags = tags
            self._border = self._shape(element)
            return
        if tags.get("boundary") == "administrative" and element["type"] == "relation":
            self._add_boundary(element, tags)
        elif element["type"] == "way" and (line := _line_of(tags)):
            layer, kind = line
            if len(points := self._points(element.get("geometry", ()))) > 1:
                self._lines[layer][kind, _name(tags)].append(points)
        elif (area := _area_of(tags)) and (shape := self._shape(element)):
            contours = {"contours": [_steps(ring) for ring in shape.rings]}
            name = None if area == "buildings" else _name(tags)
            self._areas[area].append({"name": name} | contours if name else contours)

    def file(self, today: date) -> bytes:
        if self._tags is None:
            raise CityError(CityProblem.NOT_FOUND)
        if not self._lines["roads"] and not self._areas["buildings"]:
            raise CityError(CityProblem.TOO_LITTLE)
        about = _About(
            city=City(self._place.city.id, _name(self._tags) or self._place.city.name, self._place.city.center),
            name_en=self._tags.get("name:en"),
            region=self._place.region,
            date=today,
            border=tuple(map(_steps, self._border.rings)) if self._border else (),
            districts=tuple(
                _District(id=one.id, name=one.name, name_en=one.name_en, contours=tuple(map(_steps, one.shape.rings)))
                for one in self._districts()
            ),
        )
        rows = [ABOUT.dump_json(about, exclude_none=True).decode()]
        for layer, groups in self._lines.items():
            items = (
                {"kind": kind} | ({"name": name} if name else {}) | {"lines": [_steps(line) for line in lines]}
                for (kind, name), lines in groups.items()
            )
            rows.append(_row(layer, items))
        rows += [_row(layer, iter(items)) for layer, items in self._areas.items()]
        return gzip.compress("\n".join(rows).encode(), PACKED, mtime=0)

    def _districts(self) -> tuple[Boundary, ...]:
        if self._border is None or self._tags is None:
            return ()
        return parts_of(self._border, _level(self._tags), self._boundaries)

    def _add_boundary(self, element: dict[str, Any], tags: dict[str, str]) -> None:
        name, level, shape = _name(tags), _level(tags), self._shape(element)
        if name and level and shape and _id(element) != self._place.city.id:
            self._boundaries.append(Boundary(_id(element), name, tags.get("name:en"), level, shape))

    def _shape(self, element: dict[str, Any]) -> Shape | None:
        ways = [one for one in element.get("members", (element,)) if one["type"] == "way" and one.get("geometry")]
        outer, holes = (
            closed(self._points(one["geometry"]) for one in ways if (one.get("role") == "inner") is hole)
            for hole in (False, True)
        )
        return Shape(outer, holes) if outer else None

    def _points(self, geometry: Iterable[dict[str, float] | None]) -> Line:
        """З градусів у кроки від центра. Однакові сусідні точки зливаємо."""
        points: list[tuple[int, int]] = []
        for one in geometry:
            if one is None:
                continue
            x = round((one["lon"] - self._longitude) * self._east)
            y = round((one["lat"] - self._latitude) * self._north)
            if not points or points[-1] != (x, y):
                points.append((x, y))
        return points


def _line_of(tags: dict[str, str]) -> tuple[str, str] | None:
    """Шар і різновид лінії."""
    road = tags.get("highway", "").removesuffix("_link")
    if road in ROADS and tags.get("area") != "yes":
        return "roads", road
    if tags.get("railway") == "rail":
        return "railways", "rail"
    underground = tags.get("tunnel", "no") != "no" or tags.get("location") == "underground"
    if (water := tags.get("waterway")) in ("river", "stream", "canal") and not underground:
        return "rivers", str(water)
    return None


def _area_of(tags: dict[str, str]) -> str | None:
    if tags.get("building", "no") != "no":
        return "buildings"
    if tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
        return "water"
    if tags.get("natural") == "wood" or tags.get("landuse") == "forest":
        return "forests"
    return "parks" if tags.get("leisure") == "park" else None


def _id(element: dict[str, Any]) -> str:
    return f"{element['type']}/{element['id']}"


def _name(tags: dict[str, str]) -> str | None:
    return tags.get("name:uk") or tags.get("name")


def _level(tags: dict[str, str]) -> int | None:
    level = tags.get("admin_level", "")
    return int(level) if level.isdecimal() else None


def _steps(line: Line | Ring) -> tuple[int, ...]:
    x, y = line[0]
    steps = [x, y]
    for next_x, next_y in line[1:]:
        steps += (next_x - x, next_y - y)
        x, y = next_x, next_y
    return tuple(steps)


def _metres(steps: tuple[int, ...], step: float) -> tuple[tuple[float, float], ...]:
    x = y = 0
    points = []
    for dx, dy in zip(steps[::2], steps[1::2], strict=True):
        x, y = x + dx, y + dy
        points.append((round(x * step, 1), round(y * step, 1)))
    return tuple(points)


def _row(layer: str, items: Iterator[Item]) -> str:
    """По одному об'єкту: інакше на великому місті весь Python на секунду завмирав би, а з ним і політ."""
    dumped = ",".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in items)
    return f'{{"layer":"{layer}","items":[{dumped}]}}'
