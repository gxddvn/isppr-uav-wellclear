"""
Від сторінки йдуть команди з номером, від програми — відповіді на них, знімки й події.

Команди польоту й правок, знімки й події описано в сесії. Тут решта: те, що виконує вікно, і сама розмова.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from omyn.core.world import Control, FaultCode
from omyn.data.cities import CityProblem, SavedCity, Stage
from omyn.data.demos import Demo
from omyn.data.project import ProjectProblem
from omyn.data.settings import Language, Theme
from omyn.session import Command, Refusal, Update

CONTRACT_VERSION = 1  # зростає, коли стара сторінка вже не зрозуміє нову програму


@dataclass(frozen=True, slots=True)
class Open:
    """Сторінка відкрилася й чекає на все, що треба показати."""

    type: Literal["open"] = "open"


@dataclass(frozen=True, slots=True)
class ChangeSettings:
    """Поле None — не міняти."""

    language: Language | None = None
    theme: Theme | None = None
    control: Control | None = None  # хто маневрує в новій сцені
    type: Literal["change_settings"] = "change_settings"


@dataclass(frozen=True, slots=True)
class FindCity:
    """Пошукати місто чи село в інтернеті. Знайдене прийде згодом, повідомленням found."""

    text: str
    type: Literal["find_city"] = "find_city"


@dataclass(frozen=True, slots=True)
class DownloadCity:
    """Завантажити карту: знайденого місця або міста, у якому стоїть сцена. Хід роботи — повідомленнями download."""

    id: str
    type: Literal["download_city"] = "download_city"


@dataclass(frozen=True, slots=True)
class CancelDownload:
    type: Literal["cancel_download"] = "cancel_download"


@dataclass(frozen=True, slots=True)
class RemoveCity:
    """Видалити завантажену карту."""

    id: str
    type: Literal["remove_city"] = "remove_city"


# Ці закінчують політ і забувають сцену. Якщо в ній є незбережене, відмовляємо: unsaved. lose — людина вже
# відповіла, що воно не потрібне
@dataclass(frozen=True, slots=True)
class NewScene:
    """Порожня сцена. city — у якому місті, його карта вже має бути на комп'ютері. Без нього — у тому самому."""

    city: str | None = None
    lose: bool = False
    type: Literal["new_scene"] = "new_scene"


@dataclass(frozen=True, slots=True)
class OpenDemo:
    """Готовий сценарій, з яким показуємо програму."""

    demo: Demo
    lose: bool = False
    type: Literal["open_demo"] = "open_demo"


@dataclass(frozen=True, slots=True)
class OpenFile:
    """Файл людина вибирає в системному вікні."""

    lose: bool = False
    type: Literal["open_file"] = "open_file"


@dataclass(frozen=True, slots=True)
class Leave:
    """Закрити програму."""

    lose: bool = False
    type: Literal["leave"] = "leave"


@dataclass(frozen=True, slots=True)
class SaveFile:
    """Записати сцену. Куди, питаємо вперше або коли просять інший файл."""

    elsewhere: bool = False
    type: Literal["save_file"] = "save_file"


class Outside(StrEnum):
    """Що програма вміє відкрити поза своїм вікном."""

    LICENSES = "licenses"  # тека з текстами ліцензій
    CODE = "code"  # сторінка проєкту в браузері


@dataclass(frozen=True, slots=True)
class OpenOutside:
    what: Outside
    type: Literal["open_outside"] = "open_outside"


DeskCommand = (
    ChangeSettings
    | FindCity
    | DownloadCity
    | CancelDownload
    | RemoveCity
    | NewScene
    | OpenDemo
    | OpenFile
    | SaveFile
    | OpenOutside
    | Leave
)


@dataclass(frozen=True, slots=True)
class PageMessage:
    number: int  # з цим номером прийде відповідь
    command: Annotated[Open | DeskCommand | Command, Field(discriminator="type")]


@dataclass(frozen=True, slots=True)
class Hello:
    """Перше, що чує сторінка."""

    version: str  # версія програми, для людини
    contract: int = CONTRACT_VERSION
    type: Literal["hello"] = "hello"


@dataclass(frozen=True, slots=True)
class SettingsNow:
    language: Language
    theme: Theme
    control: Control
    type: Literal["settings"] = "settings"


@dataclass(frozen=True, slots=True)
class ReadyCity:
    """Місто, карта якого вже на цьому комп'ютері."""

    id: str
    name: str
    name_en: str | None
    region: str
    megabytes: float
    shipped: bool  # іде разом із програмою, видалити не можна

    @classmethod
    def of(cls, saved: SavedCity) -> "ReadyCity":
        info = saved.info
        megabytes = round(saved.megabytes, 1)
        return cls(info.city.id, info.city.name, info.name_en, info.region, megabytes, saved.shipped)


@dataclass(frozen=True, slots=True)
class CitiesNow:
    cities: tuple[ReadyCity, ...]
    type: Literal["cities"] = "cities"


@dataclass(frozen=True, slots=True)
class FoundCity:
    """Місце, карту якого можна завантажити."""

    id: str
    name: str
    region: str  # область розрізняє села з однаковою назвою


@dataclass(frozen=True, slots=True)
class CitiesFound:
    text: str  # що шукали
    places: tuple[FoundCity, ...]  # порожньо й без problem — такого місця немає
    problem: CityProblem | None = None
    type: Literal["found"] = "found"


@dataclass(frozen=True, slots=True)
class Download:
    """Як іде завантаження карти."""

    id: str
    name: str
    stage: Stage | None  # None — закінчилося: карта вже на комп'ютері або problem каже, чому ні
    megabytes: float = 0.0
    share: float | None = None  # від 0 до 1, коли відомо
    problem: CityProblem | None = None
    type: Literal["download"] = "download"


@dataclass(frozen=True, slots=True)
class DistrictName:
    id: str
    name: str
    name_en: str | None


@dataclass(frozen=True, slots=True)
class ProjectNow:
    """Що відкрито. Приходить з новою сценою і після запису у файл."""

    name: str | None  # назва файлу. None — ще не збережено
    scene: int  # котра це сцена від запуску: інше число — камеру й вибір починаємо спочатку
    districts: tuple[DistrictName, ...]  # райони міста: їм можна задати мінімальну висоту
    demo: Demo | None = None  # відкрито готовий сценарій, і його ще не записали у свій файл
    type: Literal["project"] = "project"


@dataclass(frozen=True, slots=True)
class Leaving:
    """Людина закриває вікно, а в сцені є незбережене. Сторінка питає й відповідає командою leave."""

    type: Literal["leaving"] = "leaving"


class DeskRefusal(StrEnum):
    """Чому не виконано те, що стосується файлів. Словами це пояснює сторінка."""

    CITY_IN_USE = "city_in_use"  # на цій карті стоїть сцена
    NO_SUCH_CITY = "no_such_city"  # карти немає на комп'ютері або такого місця не знаходили
    UNSAVED = "unsaved"  # спершу треба спитати
    NOT_CHOSEN = "not_chosen"  # людина закрила системне вікно, не вибравши файлу


class ProblemCode(StrEnum):
    BAD_MESSAGE = "bad_message"  # сторінка надіслала те, чого програма не розуміє
    INTERNAL = "internal"  # помилка в самій програмі, подробиці в журналі


@dataclass(frozen=True, slots=True)
class Reply:
    """Команду виконано, або чому ні."""

    number: int
    refused: Refusal | FaultCode | DeskRefusal | ProjectProblem | ProblemCode | None = None
    least: float | None = None  # дозволені межі, якщо відмовлено через число
    most: float | None = None
    created: str | None = None  # номер об'єкта, якого додала команда
    type: Literal["reply"] = "reply"


@dataclass(frozen=True, slots=True)
class Problem:
    """Помилка, яка не є відповіддю на команду."""

    code: ProblemCode
    type: Literal["problem"] = "problem"


ProgramMessage = (
    Hello | SettingsNow | CitiesNow | CitiesFound | Download | ProjectNow | Leaving | Update | Reply | Problem
)

PAGE: TypeAdapter[PageMessage] = TypeAdapter(PageMessage)
PROGRAM: TypeAdapter[ProgramMessage] = TypeAdapter(Annotated[ProgramMessage, Field(discriminator="type")])


def read_page(text: str) -> PageMessage:
    """Команда від сторінки. Незрозуміла — pydantic.ValidationError, це ValueError."""
    return PAGE.validate_json(text)


def write_program(message: ProgramMessage) -> str:
    return PROGRAM.dump_json(message).decode()
