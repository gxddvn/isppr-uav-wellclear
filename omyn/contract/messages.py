"""
Від сторінки йдуть команди з номером, від програми — відповіді на них, знімки й події.

Команди польоту й правок, знімки й події описано в сесії. Тут решта: те, що виконує вікно, і сама розмова.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from omyn.core.world import Control, FaultCode
from omyn.data.cities import SavedCity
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
class RemoveCity:
    """Видалити завантажену карту."""

    id: str
    type: Literal["remove_city"] = "remove_city"


DeskCommand = ChangeSettings | RemoveCity


@dataclass(frozen=True, slots=True)
class PageMessage:
    number: int  # з цим номером прийде відповідь
    command: Annotated[Open | DeskCommand | Command, Field(discriminator="type")]


@dataclass(frozen=True, slots=True)
class Hello:
    """Перше, що чує сторінка."""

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


class DeskRefusal(StrEnum):
    """Чому не виконано те, що стосується файлів. Словами це пояснює сторінка."""

    CITY_IN_USE = "city_in_use"  # на цій карті стоїть сцена
    CANNOT_WRITE = "cannot_write"


class ProblemCode(StrEnum):
    BAD_MESSAGE = "bad_message"  # сторінка надіслала те, чого програма не розуміє
    INTERNAL = "internal"  # помилка в самій програмі, подробиці в журналі


@dataclass(frozen=True, slots=True)
class Reply:
    """Команду виконано, або чому ні."""

    number: int
    refused: Refusal | FaultCode | DeskRefusal | ProblemCode | None = None
    least: float | None = None  # дозволені межі, якщо відмовлено через число
    most: float | None = None
    created: str | None = None  # номер об'єкта, якого додала команда
    type: Literal["reply"] = "reply"


@dataclass(frozen=True, slots=True)
class Problem:
    """Помилка, яка не є відповіддю на команду."""

    code: ProblemCode
    type: Literal["problem"] = "problem"


ProgramMessage = Hello | SettingsNow | CitiesNow | Update | Reply | Problem

PAGE: TypeAdapter[PageMessage] = TypeAdapter(PageMessage)
PROGRAM: TypeAdapter[ProgramMessage] = TypeAdapter(Annotated[ProgramMessage, Field(discriminator="type")])


def read_page(text: str) -> PageMessage:
    """Команда від сторінки. Незрозуміла — pydantic.ValidationError, це ValueError."""
    return PAGE.validate_json(text)


def write_program(message: ProgramMessage) -> str:
    return PROGRAM.dump_json(message).decode()
