"""Складає для сторінки повідомлення про те, що змінилося. Числа заокруглює: міліметрів вистачає всім."""

from collections.abc import Mapping
from dataclasses import replace

from omyn.core import motion
from omyn.core.alerts import Alert, Pair
from omyn.core.encounter import Apart
from omyn.core.motion import Flying, Route
from omyn.core.risk import Reason, assess
from omyn.core.world import AtEnd, Ground, Obstacle
from omyn.session.situation import Proposal, Situation
from omyn.session.updates import (
    AircraftNow,
    Event,
    Events,
    Frame,
    Routes,
    Scene,
    State,
    Suggestion,
    Suggestions,
    Threat,
    Threats,
    Update,
)


class News:
    """Пам'ятає, що вже розповіли, і розповідає лише нове."""

    def __init__(self) -> None:
        self._scene: Scene | None = None
        self._routes: dict[str, tuple[object, float, Route]] | None = None  # з чого складено шлях, коли і сам шлях
        self._alerts: Mapping[Pair, Alert] | None = None
        self._threats: tuple[Threat, ...] | None = None
        self._proposals: Mapping[str, Proposal] | None = None
        self._suggestions: tuple[Suggestion, ...] | None = None
        self._events: tuple[Event, ...] | None = None

    def since_last(self, scene: Scene, now: Situation, ground: Ground) -> list[Update]:
        news: list[Update] = []
        if scene != self._scene:
            self._scene = scene
            news.append(scene)
        if self._lay_out(now, ground, scene.scenario.obstacles):
            news.append(Routes(tuple(route for *_, route in (self._routes or {}).values())))
        if now.alerts is not self._alerts:  # той самий словник — ті самі тривоги, складати їх заново не треба
            self._alerts = now.alerts
            threats = tuple(map(_threat, sorted(now.alerts.values(), key=_urgency)))
            if threats != self._threats:
                self._threats = threats
                news.append(Threats(threats, max((threat.risk for threat in threats), default=0.0)))
        if now.proposals is not self._proposals:
            self._proposals = now.proposals
            suggestions = tuple(map(_suggestion, now.proposals.values()))
            if suggestions != self._suggestions:
                self._suggestions = suggestions
                news.append(Suggestions(suggestions))
        if now.events != self._events:
            self._events = now.events
            news.append(Events(now.events))
        return news

    def _lay_out(self, now: Situation, ground: Ground, obstacles: tuple[Obstacle, ...]) -> bool:
        """Складає шляхи тим, хто летітиме інакше. Каже, чи є нові."""
        known = self._routes
        routes = {}
        changed = known is None or len(known) != len(now.flight.flying)
        for one in now.flight.flying:
            made_of = one, obstacles, ground
            time, id = now.flight.time, one.aircraft.id
            route = (known or {}).get(id)
            if route is None or route[0] != made_of or _other_lap(one, route[1], time, route[2]):
                route, changed = (made_of, time, motion.lay_out(one, time, ground, obstacles)), True
            routes[id] = route
        self._routes = routes
        return changed


def _other_lap(one: Flying, made_at: float, time: float, route: Route) -> bool:
    """Хто літає по колу, для того кінець маршруту — це кінець теперішнього кола."""
    return one.aircraft.at_end is AtEnd.REPEAT and route.ends is not None and not made_at <= time < route.ends


def frame(now: Situation, ground: Ground, state: State, rate: float, since: float, till: float) -> Frame:
    flight = now.flight
    return Frame(
        time=round(flight.time, 2),
        state=state,
        rate=rate,
        since=round(since, 2),
        till=round(till, 2),
        aircraft=tuple(
            AircraftNow(
                id=one.aircraft.id,
                x=round(place.x, 3),
                y=round(place.y, 3),
                altitude=round(place.altitude, 3),
                min_altitude=lowest,
                course=round(place.course, 3),
                speed=round(place.speed, 2),
                level=now.level(one.aircraft.id),
            )
            for one, place, lowest in zip(flight.flying, flight.states(), flight.floors(ground), strict=True)
        ),
    )


def _threat(alert: Alert) -> Threat:
    met, risk = alert.encounter, assess(alert.encounter)
    return Threat(
        one=met.one,
        other=met.other,
        level=alert.level,
        meeting=met.meeting,
        now=_rounded(met.now),
        closest=_rounded(met.closest),
        closest_in=round(met.closest_in, 1),
        x=round(met.x, 1),
        y=round(met.y, 1),
        altitude=round(met.altitude, 1),
        violation_in=None if met.violation_in is None else round(met.violation_in, 1),
        nmac_in=None if met.nmac_in is None else round(met.nmac_in, 1),
        risk=round(risk.value, 2),
        reasons=tuple(Reason(one.code, round(one.value, 1), round(one.weight, 2)) for one in risk.reasons),
    )


def _suggestion(proposal: Proposal) -> Suggestion:
    advice = proposal.advice
    options = tuple(
        replace(one, score=round(one.score, 2), closest=one.closest and _rounded(one.closest)) for one in advice.options
    )
    path = tuple((round(x, 1), round(y, 1), round(altitude, 1)) for x, y, altitude in proposal.path)
    act_at = None if proposal.act_at is None else round(proposal.act_at, 2)
    return Suggestion(advice.id, advice.criterion, round(advice.risk, 2), options, path, act_at)


def _rounded(apart: Apart) -> Apart:
    return Apart(round(apart.horizontal, 1), round(apart.vertical, 1))


def _urgency(alert: Alert) -> tuple[float, ...]:
    """Найнебезпечніша загроза перша."""
    met = alert.encounter
    return -alert.level.rank, met.closest_in if met.violation_in is None else met.violation_in, met.zones
