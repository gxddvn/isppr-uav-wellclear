"""
Карта міста з Overpass: один запит на місто, відповідь читаємо об'єкт за об'єктом.

Для великого міста це сотні мегабайтів тексту, тому цілком у пам'ять його не розгортаємо.
"""

import codecs
import json
import re
from collections.abc import Iterator
from typing import Any

from omyn.data.cities.problems import CityError, CityProblem
from omyn.data.cities.search import ID, Place
from omyn.data.cities.service import Answer, Services, Watch, ask_packed

# Дороги для машин, від магістралі до проїзду, і дороги для людей
ROADS = (
    "motorway trunk primary secondary tertiary unclassified residential living_street road service track "
    "pedestrian footway path cycleway steps"
).split()

# Скільки метрів брати навколо місця, яке на карті є лише точкою. Село — як у пробах, решта — наше припущення
AROUND = {"city": 10_000, "town": 5_000}
AROUND_VILLAGE = 2_000

# Рівні 2–4 — країни й області: місто з ними межує, а важать вони мегабайти
CONTENT = """
(
way({where})[highway~"^({roads})(_link)?$"];
way({where})[railway=rail];
way({where})[building];
rel({where})[building][type=multipolygon];
way({where})[natural~"^(water|wood)$"];
rel({where})[natural~"^(water|wood)$"][type=multipolygon];
way({where})[waterway~"^(river|stream|canal|riverbank)$"];
way({where})[leisure=park];
rel({where})[leisure=park][type=multipolygon];
way({where})[landuse=forest];
rel({where})[landuse=forest][type=multipolygon];
);
out geom qt;
"""
BOUNDARIES = """
rel(area.inside)[boundary=administrative][admin_level~"^([5-9]|1[0-9])$"];
out geom;
"""
SETTINGS = "[out:json][timeout:170][maxsize:1073741824];"  # секунди й байти на сервері

START = re.compile(r'"elements"\s*:\s*\[')
BETWEEN = " \t\r\n,"
REMARK = re.compile(r'"remark"\s*:\s*"((?:[^"\\]|\\.)*)"')


def load(place: Place, services: Services, watch: Watch, *, strict: bool = False) -> Answer:
    return ask_packed(services.map, {"data": query(place)}, watch, strict=strict)


def query(place: Place) -> str:
    match = ID.fullmatch(place.city.id)
    if match is None:
        raise CityError(CityProblem.NOT_FOUND, "це не номер місця")
    kind, number = match.groups()
    roads = "|".join(ROADS)
    if kind == "node":  # межі немає: беремо коло
        latitude, longitude = place.city.center
        where = f"around:{AROUND.get(place.kind, AROUND_VILLAGE)},{latitude:.6f},{longitude:.6f}"
        return f"{SETTINGS}\nnode({number});\nout;{CONTENT.format(where=where, roads=roads)}"
    border = f"{'rel' if kind == 'relation' else 'way'}({number})->.place;\n.place out geom;\n"
    content = CONTENT.format(where="area.inside", roads=roads)
    return f"{SETTINGS}\n{border}.place map_to_area->.inside;{content}{BOUNDARIES}"


def elements(answer: Answer, watch: Watch) -> Iterator[dict[str, Any]]:
    """
    Об'єкти карти по одному. Перший — саме місце, якщо воно є.

    Коли серверу забракло часу чи пам'яті, він однаково відповідає «все гаразд», а помилку дописує після об'єктів.
    """
    pieces = codecs.iterdecode(answer.pieces(watch), "utf-8", errors="replace")
    text = ""
    while (start := START.search(text)) is None:
        if not (more := next(pieces, "")):
            raise CityError(CityProblem.SERVICE_FAILED, f"не схоже на карту: {text[:200]}")
        text += more
    at = start.end()
    decoder = json.JSONDecoder()
    while True:
        while at < len(text) and text[at] in BETWEEN:
            at += 1
        if text.startswith("]", at):
            break
        try:
            element, at = decoder.raw_decode(text, at)
        except ValueError:  # об'єкт не вмістився: дочитуємо, щоразу вдвічі більше
            more = _at_least(len(text) - at + 1, pieces)
            if not more:
                raise CityError(CityProblem.SERVICE_FAILED, "відповідь обірвалася") from None
            text, at = text[at:] + more, 0
        else:
            yield element
    if (remark := REMARK.search(text[at:] + "".join(pieces))) and "error" in remark[1]:
        heavy = "timed out" in remark[1] or "memory" in remark[1]
        raise CityError(CityProblem.TOO_BIG if heavy else CityProblem.SERVICE_FAILED, remark[1])


def _at_least(length: int, pieces: Iterator[str]) -> str:
    more = ""
    while len(more) < length and (piece := next(pieces, "")):
        more += piece
    return more
