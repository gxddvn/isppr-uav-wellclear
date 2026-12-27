"""Пошук міста чи села за назвою, через Photon. Кілька місць з однаковою назвою розрізняє область."""

import json
import re
from dataclasses import dataclass, replace
from typing import Any

from omyn.core.world import City
from omyn.data.cities.problems import CityError, CityProblem
from omyn.data.cities.service import Progress, Services, Stage, Watch, ask

FOUND_AT_MOST = 10
SHORTEST = 3  # літери: коротше сервіс знаходить будь-що
TYPES = {"N": "node", "W": "way", "R": "relation"}
KINDS = ("city", "town", "village", "hamlet", "municipality", "borough", "isolated_dwelling")
ID = re.compile(r"(node|way|relation)/([1-9]\d{0,18})")


@dataclass(frozen=True, slots=True)
class Place:
    """Місто чи село, яке можна завантажити."""

    city: City
    region: str = ""  # «Косівський район, Івано-Франківська область, Україна»
    kind: str = ""  # city, town, village… Від нього залежить, скільки брати навколо місця, яке не має меж


def is_place(id: str) -> bool:
    """Номер місця потрапляє в запит і в назву файлу, а прийти може з чужого проєкту."""
    return ID.fullmatch(id) is not None


def search(text: str, services: Services, watch: Watch, language: str = "uk") -> tuple[Place, ...]:
    """Місця, схожі на text. Порожньо — нічого не знайдено."""
    text = " ".join(text.split())
    if len(text) < SHORTEST:
        return ()
    fields = [
        ("q", text[:200]),
        ("limit", str(FOUND_AT_MOST)),
        ("lang", "en" if language == "en" else "default"),  # default — назви мовою самого місця
        ("osm_tag", "place"),
    ]
    answer = ask(services.search, fields, watch)
    try:
        features = json.loads(b"".join(answer.pieces(watch)))["features"]
        places = [_place(feature) for feature in features]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise CityError(CityProblem.SERVICE_FAILED, "незрозуміла відповідь пошуку") from error
    found: dict[str, Place] = {}
    for place in places:
        if place:
            found.setdefault(place.city.id, place)
    return tuple(found.values())


def recognised(place: Place, services: Services, watch: Watch) -> Place:
    """
    Про місто з чужого проєкту відомі лише номер, назва й центр. Область і розмір підкаже пошук, а як не підкаже, то
    завантажимо й так.
    """
    if place.kind:
        return place
    try:
        found = search(place.city.name, services, lambda progress: watch(Progress(Stage.ASK)))
    except CityError:
        return place
    return next((replace(one, city=place.city) for one in found if one.city.id == place.city.id), place)


def _place(feature: dict[str, Any]) -> Place | None:
    about = feature["properties"]
    longitude, latitude = map(float, feature["geometry"]["coordinates"])
    kind, name = about.get("osm_value"), about.get("name")
    id = f"{TYPES.get(about.get('osm_type'))}/{about.get('osm_id')}"
    if kind not in KINDS or not name or not is_place(id):
        return None
    region = dict.fromkeys(about[level] for level in ("county", "state", "country") if about.get(level))
    region.pop(name, None)  # Київ сам собі область
    return Place(City(id, name, (latitude, longitude)), ", ".join(region), kind)
