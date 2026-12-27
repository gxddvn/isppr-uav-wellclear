"""
Файли старої програми, до версії 1.0. Міста в них немає: це завжди Київ.

Там інші осі й одиниці:

    position  [x, висота, z] у метрах від середини старої карти, x на захід, z на північ;
    rotation  [_, курс, _] у градусах проти годинникової стрілки, 0 — на північ;
    speed     км/год;
    райони    за назвою, а не за номером.

Найстаріші файли ще й розділяли курс на поворот 3D-моделі й напрям руху move_vector: [убік, вгору, вперед].
"""

import logging
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from omyn.core.world import Aircraft, Control, District, Kind, Obstacle, ObstacleKind, Place, Scenario
from omyn.data import KYIV
from omyn.data.geography import Projection

# Середина старої карти: на захід і схід від неї було по 0,28°, на північ і південь по 0,18°
OLD_CENTER = ((50.230289 + 50.5913347) / 2, (30.229035 + 30.7890096) / 2)
OLD_METRES = 111_320.0  # стільки стара програма рахувала в градусі широти
KMH = 3.6  # км/год в 1 м/с

# Мінімальні висоти, які в старій програмі були від початку. Файл записував їх не завжди
OLD_HEIGHTS = {
    "Голосіївський район": 35.0,
    "Солом'янський район": 30.0,
    "Святошинський район": 25.0,
    "Дарницький район": 30.0,
    "Дніпровський район": 30.0,
    "Деснянський район": 25.0,
    "Оболонський район": 30.0,
    "Подільський район": 30.0,
    "Печерський район": 45.0,
    "Шевченківський район": 40.0,
}
USUAL_NAME = re.compile(r"(UAV|Plane|Cylinder|Sphere) #(\d{1,6})")

logger = logging.getLogger(__name__)

Three = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class OldObject:
    id: str
    type: Literal["UAV", "Obstacle", "CylinderModel", "SphereModel"]
    position: Three
    rotation: Three = (0.0, 0.0, 0.0)
    move_vector: Three = (0.0, 0.0, 1.0)
    altitude: float | None = None  # немає — висота з position
    speed: float = 0.0
    radius: float = 20.0  # циліндр
    height: float = 80.0
    diameter: float = 40.0  # куля лежить на своїй висоті


@dataclass(frozen=True, slots=True)
class OldProject:
    objects: tuple[OldObject, ...]
    name: str = ""
    min_altitudes: Mapping[str, float] = field(default_factory=lambda: OLD_HEIGHTS)
    control: Control = Control.ADVISE


def modernized(old: OldProject, kyiv: Iterable[District] = ()) -> Scenario:
    """Та сама сцена в новій програмі. kyiv — райони, щоб упізнати їх за назвою."""
    ids = {_plain(district.name): district.id for district in kyiv}
    heights = {_plain(name): altitude for name, altitude in old.min_altitudes.items()}
    if lost := heights.keys() - ids.keys():
        logger.warning("Мінімальні висоти районів, яких немає на карті, пропущено: %s", ", ".join(sorted(lost)))
    scenario = Scenario(
        city=KYIV,
        districts={ids[name]: altitude for name, altitude in heights.items() if name in ids},
        control=old.control,
    )
    for number, one in enumerate(old.objects, start=1):
        if one.type in ("UAV", "Obstacle"):
            scenario = replace(scenario, aircraft=(*scenario.aircraft, _aircraft(one, f"a{number}", scenario)))
        else:
            scenario = replace(scenario, obstacles=(*scenario.obstacles, _obstacle(one, f"o{number}", scenario)))
    return scenario


def _aircraft(old: OldObject, id: str, scenario: Scenario) -> Aircraft:
    """Старий БПЛА стає дроном-крилом: він літав 120 км/год, квадрокоптер стільки не вміє."""
    kind = Kind.WING if old.type == "UAV" else Kind.PLANE
    number, name = _called(old.id, {one.number for one in scenario.aircraft if one.kind is kind})
    x, y = _place(old)
    side, _, forward = old.move_vector
    course = -(old.rotation[1] + math.degrees(math.atan2(side, forward))) % 360
    aircraft = Aircraft(id, kind, number, Place(x, y, _altitude(old), course), old.speed / KMH, name=name)
    if math.isfinite(aircraft.speed):  # стара програма дозволяла будь-яку швидкість
        speed = min(max(aircraft.speed, aircraft.limits.slowest), aircraft.limits.fastest)
        aircraft = replace(aircraft, speed=round(speed, 2))
    return aircraft


def _obstacle(old: OldObject, id: str, scenario: Scenario) -> Obstacle:
    kind = ObstacleKind.CYLINDER if old.type == "CylinderModel" else ObstacleKind.SPHERE
    number, name = _called(old.id, {one.number for one in scenario.obstacles if one.kind is kind})
    x, y = _place(old)
    height, radius = (old.height, old.radius) if kind is ObstacleKind.CYLINDER else (old.diameter, old.diameter / 2)
    bottom = _altitude(old)
    return Obstacle(id, kind, number, x, y, top=bottom + height, radius=radius, bottom=bottom, name=name)


def _place(old: OldObject) -> tuple[float, float]:
    """Те саме місце карти в метрах від нового центра."""
    west, _, north = old.position
    latitude, longitude = OLD_CENTER
    latitude, longitude = (
        latitude + north / OLD_METRES,
        longitude - west / (OLD_METRES * math.cos(math.radians(latitude))),
    )
    x, y = Projection(*KYIV.center).to_metres(latitude, longitude)
    return round(x, 2), round(y, 2)


def _altitude(old: OldObject) -> float:
    return old.position[1] if old.altitude is None else old.altitude


def _called(id: str, taken: set[int]) -> tuple[int, str | None]:
    """Номер і назва. Звичайну назву складає сторінка, своєю мовою, тому від «UAV #1» лишається тільки номер."""
    usual = USUAL_NAME.fullmatch(id)
    if usual and int(usual[2]) not in taken and int(usual[2]) > 0:
        return int(usual[2]), None
    return next(number for number in range(1, len(taken) + 2) if number not in taken), None if usual else id


def _plain(name: str) -> str:
    """Апостроф пишуть по-різному: Солом’янський і Солом'янський — той самий район."""
    return name.replace("’", "'").replace("ʼ", "'").strip().casefold()
