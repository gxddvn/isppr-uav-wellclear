"""Рух: один крок політу. Та сама функція згодом рахуватиме й прогноз."""

import math

from omyn.core.config import STEP_S
from omyn.core.world import Aircraft, Flight, Place, Scenario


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
