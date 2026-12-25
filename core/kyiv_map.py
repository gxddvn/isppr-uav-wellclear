"""Карта Києва: де чий район і яка в ньому мінімальна висота. Як її малювати, знає app/scene3d/kyiv_map.py."""

import json
import logging
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from os import PathLike
from typing import Any

import numpy as np

from core import config

logger = logging.getLogger(__name__)

Point = tuple[float, float]  # x (на захід), z (на північ): метри від центру карти
Polygon = list[Point]


@dataclass
class District:
    name: str
    min_altitude: float  # метри
    polygons: list[Polygon]  # контури: зовнішні й дірки
    boxes: list[tuple[float, float, float, float]] = field(init=False)  # прямокутник навколо кожного контуру
    corners: list[np.ndarray] = field(init=False)  # ті самі контури для швидких розрахунків: рядок — точка (x, z)

    def __post_init__(self) -> None:
        self.boxes = []
        for polygon in self.polygons:
            xs, zs = zip(*polygon, strict=True)
            self.boxes.append((min(xs), max(xs), min(zs), max(zs)))
        self.corners = [np.array(polygon, dtype=float) for polygon in self.polygons]

    def contains(self, x: float, z: float) -> bool:
        """
        Дірка в районі — теж контур, тому точка в районі, коли навколо неї непарна кількість контурів.
        Контур має сотні точок, тому спершу дивимось, чи ми взагалі поруч із ним.
        """
        around = sum(
            west <= x <= east and south <= z <= north and point_in_polygon(x, z, polygon)
            for (west, east, south, north), polygon in zip(self.boxes, self.polygons, strict=True)
        )
        return around % 2 == 1

    def border_crossed(self, start: Point, finish: Point) -> bool:
        """Чи перетинає відрізок межу району."""
        (x1, z1), (x2, z2) = start, finish
        for (west, east, south, north), corners in zip(self.boxes, self.corners, strict=True):
            if max(x1, x2) < west or min(x1, x2) > east or max(z1, z2) < south or min(z1, z2) > north:
                continue
            side_x, side_z = (np.roll(corners, -1, axis=0) - corners).T
            to_x, to_z = (corners - np.array(start)).T
            with np.errstate(divide="ignore", invalid="ignore"):  # сторона, паралельна відрізку, його не перетинає
                scale = (x2 - x1) * side_z - (z2 - z1) * side_x
                along = (to_x * side_z - to_z * side_x) / scale
                on_side = (to_x * (z2 - z1) - to_z * (x2 - x1)) / scale
            if ((along >= 0) & (along <= 1) & (on_side >= 0) & (on_side <= 1)).any():
                return True
        return False


def to_number(value: Any) -> float:
    """Число з файлу. NaN і нескінченність JSON теж дозволяє, але на карті їм немає місця."""
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{value} — не число")
    return number


def point_in_polygon(x: float, z: float, polygon: Sequence[Point]) -> bool:
    inside = False
    for i, (x1, z1) in enumerate(polygon):
        x2, z2 = polygon[(i + 1) % len(polygon)]
        if ((z1 > z) != (z2 > z)) and (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-9) + x1):
            inside = not inside
    return inside


class KyivMap:
    def __init__(self) -> None:
        self.west = self.south = self.east = self.north = 0.0  # межі картинки з дорогами, градуси
        self.districts: list[District] = []
        self._found: dict[Point, District | None] = {}  # де вже шукали: за крок про те саме місце питають багато разів

    def load(self, bounds_path: str | PathLike[str], districts_path: str | PathLike[str]) -> None:
        """Читає межі карти й райони, які записав core/map_generator.py."""
        with open(bounds_path, encoding="utf-8") as f:
            bounds = json.load(f)
        self.west, self.south, self.east, self.north = (float(bounds[s]) for s in ("west", "south", "east", "north"))

        with open(districts_path, encoding="utf-8") as f:
            features = json.load(f)["features"]
        self.districts = [self._district(feature) for feature in features]
        self._found.clear()
        logger.info("Районів завантажено: %d", len(self.districts))

    def _district(self, feature: dict) -> District:
        properties, geometry = feature["properties"], feature["geometry"]
        rings = []
        if geometry["type"] == "Polygon":
            rings = geometry["coordinates"]
        elif geometry["type"] == "MultiPolygon":
            rings = [ring for polygon in geometry["coordinates"] for ring in polygon]
        return District(
            name=properties.get("name", "unknown"),
            min_altitude=float(properties.get("min_altitude", 0)),
            polygons=[[self.to_scene(lon, lat) for lon, lat in ring] for ring in rings],
        )

    # --- координати ---
    def to_scene(self, lon: float, lat: float) -> Point:
        """
        З градусів у метри від центру карти. Це єдине місце, де їх переводять: і для малювання, і для пошуку.
        Вісь x дивиться на захід: лише так північ попереду, висота вгорі, а схід праворуч.
        """
        centre_lon, centre_lat = (self.west + self.east) / 2, (self.south + self.north) / 2
        # градус довготи коротший за градус широти; у межах міста ця різниця стала
        metres_per_lon = config.METRES_PER_DEGREE * math.cos(math.radians(centre_lat))
        return (centre_lon - lon) * metres_per_lon, (lat - centre_lat) * config.METRES_PER_DEGREE

    @property
    def half_size(self) -> Point:
        """Від центру карти до її краю по x і по z, метри."""
        return self.to_scene(self.west, self.north)

    # --- пошук ---
    def find_district(self, x: float, z: float) -> District | None:
        if (x, z) not in self._found:
            if len(self._found) >= config.PLACES_REMEMBERED:
                self._found.clear()
            self._found[x, z] = next((d for d in self.districts if d.contains(x, z)), None)
        return self._found[x, z]

    def min_altitude_at(self, x: float, z: float) -> float:
        district = self.find_district(x, z)
        return district.min_altitude if district else 0.0

    def higher_districts(self, altitude: float) -> list[District]:
        """Райони, де мінімальна висота більша за цю."""
        return [district for district in self.districts if district.min_altitude > altitude]

    # --- мінімальні висоти ---
    def min_altitudes(self) -> dict[str, float]:
        return {d.name: d.min_altitude for d in self.districts}

    def set_min_altitude(self, name: str, altitude: float) -> None:
        for district in self.districts:
            if district.name == name:
                district.min_altitude = float(altitude)
                return

    def export_min_altitudes(self, path: str | PathLike[str]) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.min_altitudes(), f, ensure_ascii=False, indent=2)

    def import_min_altitudes(self, path: str | PathLike[str]) -> None:
        """Бере висоти з файлу. Якщо файл не підходить, кидає помилку й нічого не міняє."""
        with open(path, encoding="utf-8") as f:
            self.set_min_altitudes(json.load(f))

    def set_min_altitudes(self, data: Mapping[str, float]) -> None:
        """Висоти за назвами районів. Районів, яких немає в data, не чіпає. Помилка в data нічого не міняє."""
        altitudes = {d.name: to_number(data[d.name]) for d in self.districts if d.name in data}
        if not altitudes:
            raise ValueError("жодного знайомого району")
        for district in self.districts:
            district.min_altitude = altitudes.get(district.name, district.min_altitude)
