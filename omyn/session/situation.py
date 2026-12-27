"""
Усе, що діється в одну мить польоту: де хто, які тривоги й поради та що вже сталося.

Незмінне: крок створює нову мить, а стара лишається для перемотки й для «Скасувати».
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace

from omyn.core import alerts, config
from omyn.core.advisor import Advice
from omyn.core.alerts import Alert, Level, Pair
from omyn.core.encounter import encounters
from omyn.core.motion import Flight
from omyn.core.world import Scenario
from omyn.session.updates import Event, EventCode

ALERT_EVERY = round(config.ALERT_EVERY_S / config.STEP_S)  # кроків
EVENTS = 200  # стільки останніх подій пам'ятаємо


@dataclass(frozen=True, slots=True)
class Proposal:
    """Порада, яка чекає на відповідь оператора."""

    advice: Advice
    path: tuple[tuple[float, float, float], ...]  # де дрон буде щосекунди, якщо послухає: x, y, висота
    step: int  # коли її пораховано
    act_at: float | None  # коли програма зробить це сама; None — вона лише радить


@dataclass(frozen=True, slots=True)
class Situation:
    flight: Flight
    # Словники щоразу нові
    alerts: Mapping[Pair, Alert] = field(default_factory=dict)
    proposals: Mapping[str, Proposal] = field(default_factory=dict)  # кому радимо
    declined: Mapping[str, Mapping[Pair, Level]] = field(default_factory=dict)  # хто відмовився і від яких загроз
    events: tuple[Event, ...] = ()

    def fly_to(self, flight: Flight, scenario: Scenario) -> "Situation":
        """Наступний крок."""
        now = replace(self, flight=flight)
        if flight.step % ALERT_EVERY:
            return now
        return now.tell(*_returns(flight)).look(scenario)

    def look(self, scenario: Scenario) -> "Situation":
        """Перевірити загрози."""
        met = encounters(self.flight, scenario.obstacles, self.alerts.keys())
        return self._with(alerts.watch(self.alerts, met, self.flight.time))

    def look_anew(self, scenario: Scenario, id: str | None = None) -> "Situation":
        """Те саме, коли план змінився: старі рівні цього апарата, а без id — усіх, уже ні про що не кажуть."""
        held = {pair: alert for pair, alert in self.alerts.items() if id is not None and id not in pair}
        after = alerts.watch(held, encounters(self.flight, scenario.obstacles, held.keys()), self.flight.time)
        return self._with(after)

    def _with(self, after: Mapping[Pair, Alert]) -> "Situation":
        return replace(self, alerts=after).tell(*_changes(self.alerts, after, self.flight.time))

    def tell(self, *events: Event) -> "Situation":
        """Дописати до стрічки подій."""
        return replace(self, events=(*self.events, *events)[-EVENTS:]) if events else self

    def level(self, id: str) -> Level:
        """Найбільша тривога, до якої причетний цей апарат."""
        return max((alert.level for pair, alert in self.alerts.items() if id in pair), key=_rank, default=Level.CALM)


def _changes(before: Mapping[Pair, Alert], after: Mapping[Pair, Alert], time: float) -> Iterator[Event]:
    """Події для стрічки: загроза зросла або минула. Про те, що вона трохи спала, не розповідаємо."""
    for pair, alert in after.items():
        if pair not in before or alert.level.rank > before[pair].level.rank:
            yield Event(round(time, 2), EventCode.THREAT, *pair, level=alert.level)
    for pair in before:
        if pair not in after:
            yield Event(round(time, 2), EventCode.CLEAR, *pair)


def _returns(flight: Flight) -> Iterator[Event]:
    """Хто від попередньої перевірки закінчив маневр і полетів назад на маршрут."""
    since = (flight.step - ALERT_EVERY) * config.STEP_S
    for one in flight.flying:
        order = one.track.order
        if order and order.until is not None and since <= order.until < flight.time:
            yield Event(round(flight.time, 2), EventCode.RETURN, one.aircraft.id)


def _rank(level: Level) -> int:
    return level.rank
