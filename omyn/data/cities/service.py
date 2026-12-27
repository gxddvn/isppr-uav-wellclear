"""
Запити до двох сервісів OpenStreetMap: Photon шукає місце за назвою, Overpass віддає карту.

Запитів має бути мало: пошук — після паузи у введенні, карта — один раз на місто. Умови обох сервісів розібрано в ноті
city-map-data.
"""

import gzip
import http.client
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum

from omyn.data.cities.problems import CityError, CityProblem

CLIENT = "drone-flight-simulator/1.0"  # так програма називає себе сервісам
ANSWER_S = 200  # Overpass рахує до 170 с, перш ніж щось відповісти
PIECE = 1 << 18  # байтів за раз
MOST_RECEIVED = 150_000_000  # байтів. Київ — близько 40 мільйонів
MOST_UNPACKED = 1_500_000_000
BUSY = {429, 502, 503, 504}


@dataclass(frozen=True, slots=True)
class Services:
    """Адреси, за якими шукаємо й завантажуємо. Їх можна змінити в налаштуваннях, якщо якийсь сервіс закриється."""

    search: str = "https://photon.komoot.io/api/"
    map: str = "https://overpass-api.de/api/interpreter"


class Stage(StrEnum):
    ASK = "ask"  # сервер готує відповідь
    LOAD = "load"
    PREPARE = "prepare"


@dataclass(frozen=True, slots=True)
class Progress:
    stage: Stage
    megabytes: float = 0.0  # уже отримано
    share: float | None = None  # від 0 до 1. Скільки всього важить карта, сервер не каже, тому під час LOAD тут None


# Дізнається про хід роботи. Щоб зупинити її, кидає Cancelled
Watch = Callable[[Progress], None]


@dataclass(frozen=True, slots=True)
class Answer:
    body: bytes
    packed: bool

    def pieces(self, watch: Watch) -> Iterator[bytes]:
        """Розпаковує потроху: відповідь про велике місто цілком зайняла б гігабайт."""
        unpacker = zlib.decompressobj(wbits=31)
        unpacked = 0
        for start in range(0, len(self.body), PIECE):
            watch(Progress(Stage.PREPARE, len(self.body) / 1e6, start / len(self.body)))
            piece = self.body[start : start + PIECE]
            try:
                piece = unpacker.decompress(piece) if self.packed else piece
            except zlib.error as error:
                raise CityError(CityProblem.SERVICE_FAILED, "не розпаковується") from error
            unpacked += len(piece)
            if unpacked > MOST_UNPACKED:
                raise CityError(CityProblem.TOO_BIG)
            yield piece


def ask(address: str, fields: dict[str, str] | list[tuple[str, str]], watch: Watch, *, post: bool = False) -> Answer:
    if not address.startswith(("https://", "http://")):  # urllib відкрив би й file://
        raise CityError(CityProblem.SERVICE_FAILED, f"адреса {address}")
    data = urllib.parse.urlencode(fields)
    request = urllib.request.Request(
        address if post else f"{address}?{data}",
        data=data.encode() if post else None,
        headers={"User-Agent": CLIENT, "Accept-Encoding": "gzip"},
    )
    watch(Progress(Stage.ASK))
    try:
        with urllib.request.urlopen(request, timeout=ANSWER_S) as response:
            body = bytearray()
            while piece := response.read(PIECE):
                body += piece
                watch(Progress(Stage.LOAD, len(body) / 1e6))
                if len(body) > MOST_RECEIVED:
                    raise CityError(CityProblem.TOO_BIG)
            return Answer(bytes(body), response.headers.get("Content-Encoding") == "gzip")
    except urllib.error.HTTPError as error:
        problem = CityProblem.SERVICE_BUSY if error.code in BUSY else CityProblem.SERVICE_FAILED
        raise CityError(problem, f"{error.code} {_reason(error)}") from error
    except TimeoutError as error:
        raise CityError(CityProblem.SERVICE_BUSY, "не відповідає") from error
    except OSError as error:  # сюди входить і URLError
        raise CityError(CityProblem.NO_INTERNET, str(error)) from error
    except http.client.HTTPException as error:
        raise CityError(CityProblem.SERVICE_FAILED, repr(error)) from error


def _reason(error: urllib.error.HTTPError) -> str:
    """Початок відповіді про помилку, для журналу."""
    try:
        body = error.read(2000)
        body = gzip.decompress(body) if error.headers.get("Content-Encoding") == "gzip" else body
    except (OSError, EOFError, http.client.HTTPException):
        return ""
    return " ".join(body.decode(errors="replace").split())[:500]
