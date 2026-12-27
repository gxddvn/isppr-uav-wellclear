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
from time import monotonic, sleep

from omyn.data.cities.problems import CityError, CityProblem

CLIENT = "drone-flight-simulator/1.0"  # так програма називає себе сервісам
ANSWER_S = 200  # Overpass рахує до 170 с, перш ніж щось відповісти
PIECE = 1 << 18  # байтів за раз
MOST_PACKED = 150_000_000  # байтів. Київ — близько 40 мільйонів
MOST_UNPACKED = 1_500_000_000
TRIES = 3  # стільки разів просимо стиснуту карту
REST_S = 3.0  # відпочинок сервера між спробами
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
    body: bytes  # завжди стиснута
    megabytes: float  # скільки прийшло з інтернету

    def pieces(self, watch: Watch) -> Iterator[bytes]:
        """Розпаковує потроху: відповідь про велике місто цілком зайняла б сотні мегабайтів."""
        unpacker = zlib.decompressobj(wbits=31)
        unpacked = 0
        for start in range(0, len(self.body), PIECE):
            watch(Progress(Stage.PREPARE, self.megabytes, start / len(self.body)))
            try:
                piece = unpacker.decompress(self.body[start : start + PIECE])
            except zlib.error as error:
                raise CityError(CityProblem.SERVICE_FAILED, "не розпаковується") from error
            unpacked += len(piece)
            if unpacked > MOST_UNPACKED:
                raise CityError(CityProblem.TOO_BIG)
            yield piece


class _Plain(Exception):
    """Відповідь не стиснуто."""


def ask_packed(address: str, fields: dict[str, str], watch: Watch, *, strict: bool = False) -> Answer:
    """
    Велика відповідь. Overpass часом надсилає її звичайним текстом, у кілька разів важчим: той самий Київ важить тоді
    не 40 МБ, а понад 150. Такої не дочитуємо, а просимо ще раз: на запити відповідають різні сервери, і стискає
    не кожен. Наостанок беремо, яка є, а strict — краще ніякої.
    """
    for left in reversed(range(TRIES)):
        try:
            return ask(address, fields, watch, post=True, plain=not (left or strict))
        except _Plain:
            if not left:
                raise CityError(CityProblem.SERVICE_BUSY, "відповідь не стиснуто") from None
        except CityError as error:  # на другу спробу поспіль сервер може сказати, що запитів забагато
            if error.problem is not CityProblem.SERVICE_BUSY or left in (0, TRIES - 1):
                raise
        until = monotonic() + REST_S
        while monotonic() < until:
            watch(Progress(Stage.ASK))  # тут роботу можуть скасувати
            sleep(min(0.1, REST_S))
    raise AssertionError("остання спроба або повертає відповідь, або пояснює, чому її немає")


def ask(
    address: str,
    fields: dict[str, str] | list[tuple[str, str]],
    watch: Watch,
    *,
    post: bool = False,
    plain: bool = True,
) -> Answer:
    """plain — чи брати нестиснуту відповідь. Ні — _Plain, ще до того, як її прочитано."""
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
            if not plain and response.headers.get("Content-Encoding") != "gzip":
                raise _Plain
            return _received(response, watch)
    except urllib.error.HTTPError as error:
        problem = CityProblem.SERVICE_BUSY if error.code in BUSY else CityProblem.SERVICE_FAILED
        raise CityError(problem, f"{error.code} {_reason(error)}") from error
    except TimeoutError as error:
        raise CityError(CityProblem.SERVICE_BUSY, "не відповідає") from error
    except OSError as error:  # сюди входить і URLError
        raise CityError(CityProblem.NO_INTERNET, str(error)) from error
    except http.client.HTTPException as error:
        raise CityError(CityProblem.SERVICE_FAILED, repr(error)) from error


def _received(response: http.client.HTTPResponse, watch: Watch) -> Answer:
    """
    Просимо стиснуту відповідь, а прийти може й звичайний текст. Тоді стискаємо самі, щоб не тримати його в пам'яті
    цілком.
    """
    packer = None if response.headers.get("Content-Encoding") == "gzip" else zlib.compressobj(level=1, wbits=31)
    body, received = bytearray(), 0
    while piece := response.read(PIECE):
        received += len(piece)
        body += packer.compress(piece) if packer else piece
        watch(Progress(Stage.LOAD, received / 1e6))
        if len(body) > MOST_PACKED or received > MOST_UNPACKED:
            raise CityError(CityProblem.TOO_BIG)
    if packer:
        body += packer.flush()
    return Answer(bytes(body), received / 1e6)


def _reason(error: urllib.error.HTTPError) -> str:
    """Початок відповіді про помилку, для журналу."""
    try:
        body = error.read(2000)
        body = gzip.decompress(body) if error.headers.get("Content-Encoding") == "gzip" else body
    except (OSError, EOFError, http.client.HTTPException):
        return ""
    return " ".join(body.decode(errors="replace").split())[:500]
