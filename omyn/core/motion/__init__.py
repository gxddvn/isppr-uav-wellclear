"""Рух: один крок політу. Та сама функція згодом рахуватиме й прогноз."""

import math
from dataclasses import dataclass

from omyn.core.config import STEP_S
from omyn.core.world import Aircraft, Place, Scenario


@dataclass(frozen=True, slots=True)
class Flight:
    """Одна мить польоту. Місця стоять у тому самому порядку, що й апарати в сценарії."""

    step: int
    places: tuple[Place, ...]

    @property
    def time(self) -> float:
        return self.step * STEP_S

    @classmethod
    def begin(cls, scenario: Scenario) -> "Flight":
        return cls(step=0, places=tuple(aircraft.start for aircraft in scenario.aircraft))


def advance(scenario: Scenario, flight: Flight) -> Flight:
    places = (_move(aircraft, place) for aircraft, place in zip(scenario.aircraft, flight.places, strict=True))
    return Flight(step=flight.step + 1, places=tuple(places))


def _move(aircraft: Aircraft, place: Place) -> Place:
    turn = aircraft.turn_rate * STEP_S
    course = math.radians(place.course + turn / 2)  # середина кроку: з курсом на його початку все коло зсувається вбік
    distance = aircraft.speed * STEP_S
    return Place(
        x=place.x + distance * math.sin(course),
        y=place.y + distance * math.cos(course),
        altitude=place.altitude,
        course=(place.course + turn) % 360,
    )
