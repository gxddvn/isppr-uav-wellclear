"""Що сесія розповідає про себе: сцена, розраховані шляхи, знімок польоту."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from omyn.core.advisor import Criterion, Option, Rule
from omyn.core.alerts import Level
from omyn.core.encounter import Apart, Meeting
from omyn.core.motion import Maneuver, Route
from omyn.core.risk import Reason
from omyn.core.world import Scenario


class State(StrEnum):
    STOPPED = "stopped"
    FLYING = "flying"
    PAUSED = "paused"


@dataclass(frozen=True, slots=True)
class Scene:
    """Що стоїть на сцені. Приходить, коли щось із цього змінилося."""

    scenario: Scenario
    can_undo: bool
    can_redo: bool
    unsaved: bool
    type: Literal["scene"] = "scene"


@dataclass(frozen=True, slots=True)
class Routes:
    """Шляхи всіх апаратів. Приходять, коли хтось летітиме інакше або шлях продовжено."""

    routes: tuple[Route, ...]
    type: Literal["routes"] = "routes"


@dataclass(frozen=True, slots=True)
class AircraftNow:
    id: str
    x: float
    y: float
    altitude: float
    min_altitude: float  # район під апаратом: нижче дрону не можна
    course: float
    speed: float
    level: Level


@dataclass(frozen=True, slots=True)
class Frame:
    """Де всі зараз."""

    time: float
    state: State
    rate: float  # у скільки разів швидше за справжній час
    since: float  # від цієї секунди
    till: float  # до цієї політ можна перемотати
    aircraft: tuple[AircraftNow, ...]
    type: Literal["frame"] = "frame"


@dataclass(frozen=True, slots=True)
class Threat:
    """Дрон one і той, з ким він небезпечно зближується. Числа вже заокруглено для показу."""

    one: str
    other: str
    level: Level
    meeting: Meeting
    now: Apart
    closest: Apart
    closest_in: float
    x: float  # де тоді буде дрон
    y: float
    altitude: float
    violation_in: float | None  # 0 — уже порушено
    nmac_in: float | None
    risk: float  # від 0 до 1
    reasons: tuple[Reason, ...]  # три найважливіші складові ризику


@dataclass(frozen=True, slots=True)
class Threats:
    """Усі загрози просто зараз, найнебезпечніша перша."""

    threats: tuple[Threat, ...]
    risk: float  # загальний: найбільший з усіх
    type: Literal["threats"] = "threats"


@dataclass(frozen=True, slots=True)
class Suggestion:
    """Порада одному дронові. Щоб прийняти, надішли Follow з маневром першого варіанта."""

    id: str
    criterion: Criterion
    risk: float
    options: tuple[Option, ...]  # найкращий варіант кожної дії; перший радимо
    # Шлях, якщо послухати, щосекунди: x, y, висота. Без повернення: коли вертатися, буде видно під час маневру
    path: tuple[tuple[float, float, float], ...]
    since: float  # коли починається цей шлях
    act_at: float | None  # у цю мить польоту програма зробить це сама; None — лише радить
    rule: Rule | None  # правило польотів, за яким обрано перший варіант


@dataclass(frozen=True, slots=True)
class Suggestions:
    """Усі поради, які чекають на відповідь."""

    suggestions: tuple[Suggestion, ...]
    type: Literal["suggestions"] = "suggestions"


class EventCode(StrEnum):
    THREAT = "threat"  # загроза з'явилася або стала небезпечнішою
    CLEAR = "clear"  # загроза минула
    MANEUVER = "maneuver"  # дрон почав маневр
    RETURN = "return"  # і повертається на маршрут
    DECLINE = "decline"  # оператор відхилив пораду


class By(StrEnum):
    """Хто вирішив."""

    OPERATOR = "operator"
    PROGRAM = "program"


@dataclass(frozen=True, slots=True)
class Event:
    """Рядок стрічки подій."""

    time: float
    code: EventCode
    one: str
    other: str | None = None
    level: Level | None = None
    maneuver: Maneuver | None = None
    by: By | None = None


@dataclass(frozen=True, slots=True)
class Events:
    """Уся стрічка, найновіші в кінці. Після перемотки вона коротша."""

    events: tuple[Event, ...]
    type: Literal["events"] = "events"


Update = Scene | Routes | Threats | Suggestions | Events | Frame
