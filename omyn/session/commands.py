"""Про що людина може попросити програму. Поле type відрізняє команди одну від одної в повідомленнях."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from omyn.core.motion import Action
from omyn.core.world import AtEnd, Control, Fault, FaultCode, Kind, ObstacleKind, Waypoint


# --- політ ---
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
class Step:
    """Пролетіти одну секунду й стати на паузу."""

    type: Literal["step"] = "step"


@dataclass(frozen=True, slots=True)
class SetRate:
    """У скільки разів швидше за справжній час показувати політ. Сам політ від цього не міняється."""

    rate: float
    type: Literal["set_rate"] = "set_rate"


@dataclass(frozen=True, slots=True)
class Rewind:
    """Перемотати до цієї секунди й стати на паузу."""

    time: float
    type: Literal["rewind"] = "rewind"


# --- поради ---
@dataclass(frozen=True, slots=True)
class Follow:
    """Виконати маневр: той, що радять, або інший. Числа — з поради, яку людина бачила, коли натискала."""

    id: str
    action: Action
    amount: float = 0.0  # метри, градуси або нова швидкість, див. Maneuver
    speed: float | None = None  # поворот разом із розгоном
    type: Literal["follow"] = "follow"


@dataclass(frozen=True, slots=True)
class Decline:
    """Відхилити пораду. Нова з'явиться, коли загроза зросте або виникне знову."""

    id: str
    type: Literal["decline"] = "decline"


# --- редактор. Поле None — не міняти ---
@dataclass(frozen=True, slots=True)
class AddAircraft:
    kind: Kind
    x: float
    y: float
    altitude: float | None = None
    course: float = 0.0
    speed: float | None = None
    type: Literal["add_aircraft"] = "add_aircraft"


@dataclass(frozen=True, slots=True)
class AddObstacle:
    kind: ObstacleKind
    x: float
    y: float
    type: Literal["add_obstacle"] = "add_obstacle"


@dataclass(frozen=True, slots=True)
class MoveAircraft:
    """Поставити апарат деінде. До старту міняється сценарій, на паузі — лише цей політ."""

    id: str
    x: float | None = None
    y: float | None = None
    altitude: float | None = None
    course: float | None = None
    type: Literal["move_aircraft"] = "move_aircraft"


@dataclass(frozen=True, slots=True)
class ChangeAircraft:
    id: str
    speed: float | None = None
    at_end: AtEnd | None = None
    name: str | None = None  # порожня — повернути звичайну
    type: Literal["change_aircraft"] = "change_aircraft"


@dataclass(frozen=True, slots=True)
class SetRoute:
    """Увесь маршрут одразу: додати, пересунути чи прибрати точку — це завжди одна дія."""

    id: str
    route: tuple[Waypoint, ...]
    type: Literal["set_route"] = "set_route"


@dataclass(frozen=True, slots=True)
class ChangeObstacle:
    id: str
    x: float | None = None
    y: float | None = None
    bottom: float | None = None
    top: float | None = None
    radius: float | None = None
    name: str | None = None
    type: Literal["change_obstacle"] = "change_obstacle"


@dataclass(frozen=True, slots=True)
class Copy:
    id: str
    type: Literal["copy"] = "copy"


@dataclass(frozen=True, slots=True)
class Remove:
    id: str
    type: Literal["remove"] = "remove"


@dataclass(frozen=True, slots=True)
class SetMinAltitude:
    """Мінімальна висота району. Без району — усієї карти, без висоти — така, як у всієї карти."""

    district: str | None = None
    altitude: float | None = None
    type: Literal["set_min_altitude"] = "set_min_altitude"


@dataclass(frozen=True, slots=True)
class SetControl:
    """Хто маневрує. Перемкнути можна й у польоті."""

    control: Control
    type: Literal["set_control"] = "set_control"


@dataclass(frozen=True, slots=True)
class Undo:
    type: Literal["undo"] = "undo"


@dataclass(frozen=True, slots=True)
class Redo:
    type: Literal["redo"] = "redo"


FlightCommand = Start | Pause | Stop | Step | SetRate | Rewind | Follow | Decline
Edit = (
    AddAircraft
    | AddObstacle
    | MoveAircraft
    | ChangeAircraft
    | SetRoute
    | ChangeObstacle
    | Copy
    | Remove
    | SetMinAltitude
    | SetControl
)
Command = FlightCommand | Edit | Undo | Redo


class Refusal(StrEnum):
    """Чому команду не виконано. Словами це пояснює сторінка."""

    ALREADY_FLYING = "already_flying"
    NOT_FLYING = "not_flying"
    PAUSE_FIRST = "pause_first"  # у польоті сцену не правимо
    NO_SUCH_OBJECT = "no_such_object"
    NO_SUCH_MOMENT = "no_such_moment"  # так далеко політ не пам'ятаємо
    NO_SUCH_RATE = "no_such_rate"
    NO_ADVICE = "no_advice"  # загроза вже минула або пораду відхилено
    CANNOT_MANEUVER = "cannot_maneuver"
    NOTHING_TO_UNDO = "nothing_to_undo"
    NOTHING_TO_REDO = "nothing_to_redo"


class Refused(Exception):
    """Команду не виконано, і нічого не змінилося."""

    def __init__(self, reason: Refusal | FaultCode, least: float | None = None, most: float | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.least = least  # дозволені межі, якщо справа в числі
        self.most = most

    @classmethod
    def because(cls, fault: Fault) -> "Refused":
        return cls(fault.code, fault.least, fault.most)
