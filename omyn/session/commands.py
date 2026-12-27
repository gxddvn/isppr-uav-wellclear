"""Про що людина може попросити програму. Поле type відрізняє команди одну від одної в повідомленнях."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


@dataclass(frozen=True, slots=True)
class Start:
    """Почати політ або продовжити після паузи."""

    type: Literal["start"] = "start"


@dataclass(frozen=True, slots=True)
class Pause:
    type: Literal["pause"] = "pause"


@dataclass(frozen=True, slots=True)
class Stop:
    """Закінчити політ: усе повертається на старт."""

    type: Literal["stop"] = "stop"


@dataclass(frozen=True, slots=True)
class Mark:
    """
    Людина натиснула на апарат.

    Тимчасова: доводить, що клік доходить до програми й назад. Її замінять справжні команди (UW-CORE-009).
    """

    aircraft: str
    type: Literal["mark"] = "mark"


Command = Start | Pause | Stop | Mark


class Refusal(StrEnum):
    """Чому команду не виконано. Словами це пояснює сторінка."""

    ALREADY_FLYING = "already_flying"
    NOT_FLYING = "not_flying"
    NO_SUCH_AIRCRAFT = "no_such_aircraft"


class Refused(Exception):
    """Команду не виконано, і нічого не змінилося."""

    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason.value)
        self.reason = reason
