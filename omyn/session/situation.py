"""
Усе, що діється в одну мить польоту: де хто, які тривоги й що вже сталося.

Незмінне: крок створює нову мить, а стара лишається для перемотки й для «Скасувати».
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace

from omyn.core import alerts, config
from omyn.core.alerts import Alert, Level, Pair
from omyn.core.encounter import encounters
from omyn.core.motion import Flight
from omyn.core.world import Scenario
from omyn.session.updates import Event, EventCode

ALERT_EVERY = round(config.ALERT_EVERY_S / config.STEP_S)  # кроків
EVENTS = 200  # стільки останніх подій пам'ятаємо


@dataclass(frozen=True, slots=True)
class Situation:
    flight: Flight
    alerts: Mapping[Pair, Alert] = field(default_factory=dict)  # словник щоразу новий
    events: tuple[Event, ...] = ()

    def fly_to(self, flight: Flight, scenario: Scenario) -> "Situation":
        """Наступний крок."""
        now = replace(self, flight=flight)
        return now.look(scenario) if flight.step % ALERT_EVERY == 0 else now

    def look(self, scenario: Scenario) -> "Situation":
        """Перевірити загрози."""
        return self._with(alerts.watch(self.alerts, encounters(self.flight, scenario.obstacles), self.flight.time))

    def look_anew(self, scenario: Scenario) -> "Situation":
        """Те саме, коли людина щось змінила на сцені: старі рівні вже ні про що не кажуть."""
        after = alerts.watch({}, encounters(self.flight, scenario.obstacles), self.flight.time)
        kept = {pair: alert for pair, alert in self.alerts.items() if pair in after}
        return replace(self, alerts=kept)._with(after)

    def _with(self, after: Mapping[Pair, Alert]) -> "Situation":
        events = (*self.events, *_changes(self.alerts, after, round(self.flight.time, 2)))
        return replace(self, alerts=after, events=events[-EVENTS:])

    def level(self, id: str) -> Level:
        """Найбільша тривога, до якої причетний цей апарат."""
        return max((alert.level for pair, alert in self.alerts.items() if id in pair), key=_rank, default=Level.CALM)


def _changes(before: Mapping[Pair, Alert], after: Mapping[Pair, Alert], time: float) -> Iterator[Event]:
    """Події для стрічки: загроза зросла або минула. Про те, що вона трохи спала, не розповідаємо."""
    for pair, alert in after.items():
        if pair not in before or alert.level.rank > before[pair].level.rank:
            yield Event(time, EventCode.THREAT, *pair, level=alert.level)
    for pair in before:
        if pair not in after:
            yield Event(time, EventCode.CLEAR, *pair)


def _rank(level: Level) -> int:
    return level.rank
