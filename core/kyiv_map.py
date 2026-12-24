"""Карта Києва: де чий район і яка в ньому мінімальна висота. Як її малювати, знає app/scene3d/kyiv_map.py."""

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from os import PathLike

from core import config

logger = logging.getLogger(__name__)

Point = tuple[float, float]  # x, z в одиницях сцени
Polygon = list[Point]


@dataclass
class District:
    name: str
    min_altitude: float  # метри
    polygons: list[Polygon]


def mirror_x(polygon: Sequence[Point]) -> Polygon:
    """Контур району так, як його намальовано на сцені: карту там віддзеркалено по x."""
    return [(-x, z) for x, z in polygon]


def point_in_polygon(x: float, z: float, polygon: Sequence[Point]) -> bool:
    inside = False
    for i, (x1, z1) in enumerate(polygon):
        x2, z2 = polygon[(i + 1) % len(polygon)]
        if ((z1 > z) != (z2 > z)) and (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-9) + x1):
            inside = not inside
    return inside


class KyivMap:
    def __init__(self) -> None:
        self.west = self.south = self.east = self.north = 0.0  # межі карти, градуси
        self.districts: list[District] = []

    def load(self, bounds_path: str | PathLike[str], districts_path: str | PathLike[str]) -> None:
        """Читає межі карти й райони, які записав core/map_generator.py."""
        with open(bounds_path, encoding="utf-8") as f:
            bounds = json.load(f)
        self.west, self.south, self.east, self.north = (float(bounds[s]) for s in ("west", "south", "east", "north"))

        with open(districts_path, encoding="utf-8") as f:
            features = json.load(f)["features"]
        self.districts = [self._district(feature) for feature in features]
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
            polygons=[self._to_scene(ring) for ring in rings],
        )

    def _to_scene(self, ring: Sequence[Sequence[float]]) -> Polygon:
        """З градусів в одиниці сцени: карта займає квадрат від -MAP_HALF_SIZE до MAP_HALF_SIZE."""
        polygon = []
        for lon, lat in ring:
            across = (lon - self.west) / (self.east - self.west)
            along = (lat - self.south) / (self.north - self.south)
            polygon.append(((across - 0.5) * config.MAP_HALF_SIZE * 2, (along - 0.5) * config.MAP_HALF_SIZE * 2))
        return polygon

    # --- пошук ---
    def find_district(self, x: float, z: float) -> District | None:
        for district in self.districts:
            if any(point_in_polygon(x, z, polygon) for polygon in district.polygons):
                return district
        return None

    def min_altitude_at(self, x: float, z: float) -> float:
        district = self.find_district(x, z)
        return district.min_altitude if district else 0.0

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
            data = json.load(f)
        altitudes = {d.name: float(data[d.name]) for d in self.districts if d.name in data}
        if not altitudes:
            raise ValueError("жодного знайомого району")
        for district in self.districts:
            district.min_altitude = altitudes.get(district.name, district.min_altitude)
