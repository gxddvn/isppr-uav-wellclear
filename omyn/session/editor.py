"""Правки сценарію: зі старого сценарію й команди — новий сценарій. Старий лишається для «Скасувати»."""

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

from omyn.core import config
from omyn.core.world import Aircraft, AtEnd, Districts, Kind, Obstacle, ObstacleKind, Place, Scenario, find_fault
from omyn.session.commands import (
    AddAircraft,
    AddObstacle,
    ChangeAircraft,
    ChangeObstacle,
    Copy,
    Edit,
    MoveAircraft,
    Refusal,
    Refused,
    Remove,
    SetControl,
    SetMinAltitude,
    SetRoute,
)


def edited(scenario: Scenario, command: Edit, new_id: Callable[[str], str]) -> tuple[Scenario, str | None]:
    """Новий сценарій і номер доданого об'єкта, якщо такий є. Не можна — Refused."""
    created = None
    match command:
        case AddAircraft():
            aircraft = _new_aircraft(scenario, command, new_id("a"))
            scenario, created = replace(scenario, aircraft=(*scenario.aircraft, aircraft)), aircraft.id
        case AddObstacle():
            obstacle = _new_obstacle(scenario, command, new_id("o"))
            scenario, created = replace(scenario, obstacles=(*scenario.obstacles, obstacle)), obstacle.id
        case Copy():
            scenario, created = _with_copy(scenario, command.id, new_id)
        case Remove(id=id):
            scenario = replace(
                scenario,
                aircraft=tuple(one for one in scenario.aircraft if one.id != id),
                obstacles=tuple(one for one in scenario.obstacles if one.id != id),
            )
        case MoveAircraft():
            start = moved(find_aircraft(scenario, command.id).start, command)
            scenario = _with_aircraft(scenario, command.id, start=start)
        case ChangeAircraft():
            changes = _given(speed=command.speed, at_end=command.at_end)
            scenario = _with_aircraft(scenario, command.id, **changes, **_name(command.name))
        case SetRoute():
            scenario = _with_aircraft(scenario, command.id, route=command.route)
        case ChangeObstacle():
            changes = _given(
                x=command.x, y=command.y, bottom=command.bottom, top=command.top, radius=command.radius
            ) | _name(command.name)
            obstacles = tuple(replace(one, **changes) if one.id == command.id else one for one in scenario.obstacles)
            scenario = replace(scenario, obstacles=obstacles)
        case SetMinAltitude():
            scenario = _with_min_altitude(scenario, command)
        case SetControl():
            scenario = replace(scenario, control=command.control)
    if fault := find_fault(scenario):
        raise Refused.because(fault)
    return scenario, created


def require(scenario: Scenario, districts: Districts, command: Edit) -> None:
    """Об'єкт чи район, про який ідеться в команді, має бути на сцені."""
    match command:
        case SetMinAltitude(district=id) if id is not None:
            if all(district.id != id for district in districts.all):
                raise Refused(Refusal.NO_SUCH_OBJECT)
        case MoveAircraft(id=id) | ChangeAircraft(id=id) | SetRoute(id=id):
            find_aircraft(scenario, id)
        case ChangeObstacle(id=id):
            if all(one.id != id for one in scenario.obstacles):
                raise Refused(Refusal.NO_SUCH_OBJECT)
        case Copy(id=id) | Remove(id=id):
            if id not in {one.id for one in scenario.aircraft} | {one.id for one in scenario.obstacles}:
                raise Refused(Refusal.NO_SUCH_OBJECT)


def find_aircraft(scenario: Scenario, id: str) -> Aircraft:
    for one in scenario.aircraft:
        if one.id == id:
            return one
    raise Refused(Refusal.NO_SUCH_OBJECT)


def moved(place: Place, command: MoveAircraft) -> Place:
    """Нове місце. Чого в команді немає, те лишається."""
    return replace(place, **_given(x=command.x, y=command.y, altitude=command.altitude, course=command.course))


def _given(**changes: Any) -> dict[str, Any]:
    return {name: value for name, value in changes.items() if value is not None}


def _name(name: str | None) -> dict[str, Any]:
    return {} if name is None else {"name": name.strip() or None}


def _with_aircraft(scenario: Scenario, id: str, **changes: Any) -> Scenario:
    return replace(
        scenario, aircraft=tuple(replace(one, **changes) if one.id == id else one for one in scenario.aircraft)
    )


def _with_min_altitude(scenario: Scenario, command: SetMinAltitude) -> Scenario:
    if command.district is None:
        return scenario if command.altitude is None else replace(scenario, min_altitude=command.altitude)
    districts = {id: altitude for id, altitude in scenario.districts.items() if id != command.district}
    if command.altitude is not None:
        districts[command.district] = command.altitude
    return replace(scenario, districts=districts)


def _new_aircraft(scenario: Scenario, command: AddAircraft, id: str) -> Aircraft:
    altitude, speed = command.altitude, command.speed
    if altitude is None:
        altitude = config.NEW_ALTITUDE.get(command.kind, config.NEW_DRONE_ALTITUDE)
    aircraft = Aircraft(id, command.kind, 1, Place(command.x, command.y, altitude, command.course), 0.0)
    return replace(
        aircraft,
        number=_free_number(command.kind, scenario.aircraft),
        speed=aircraft.limits.usual if speed is None else speed,
        at_end=AtEnd.HOVER if aircraft.can_hover else AtEnd.AHEAD,
    )


def _new_obstacle(scenario: Scenario, command: AddObstacle, id: str) -> Obstacle:
    top, radius = config.NEW_SIZE[command.kind]
    number = _free_number(command.kind, scenario.obstacles)
    return Obstacle(id, command.kind, number, command.x, command.y, top, radius)


def _with_copy(scenario: Scenario, id: str, new_id: Callable[[str], str]) -> tuple[Scenario, str]:
    shift = config.COPY_SHIFT
    for aircraft in scenario.aircraft:
        if aircraft.id == id:
            start = replace(aircraft.start, x=aircraft.start.x + shift, y=aircraft.start.y + shift)
            route = tuple(replace(point, x=point.x + shift, y=point.y + shift) for point in aircraft.route)
            number = _free_number(aircraft.kind, scenario.aircraft)
            twin = replace(aircraft, id=new_id("a"), number=number, start=start, route=route, name=None)
            return replace(scenario, aircraft=(*scenario.aircraft, twin)), twin.id
    [obstacle] = [one for one in scenario.obstacles if one.id == id]
    copy = replace(
        obstacle,
        id=new_id("o"),
        number=_free_number(obstacle.kind, scenario.obstacles),
        x=obstacle.x + shift,
        y=obstacle.y + shift,
        name=None,
    )
    return replace(scenario, obstacles=(*scenario.obstacles, copy)), copy.id


def _free_number(kind: Kind | ObstacleKind, others: Iterable[Aircraft | Obstacle]) -> int:
    """Найменший вільний номер: «Квадрокоптер 2», якщо 1 і 3 вже є."""
    taken = {one.number for one in others if one.kind == kind}
    return next(number for number in range(1, len(taken) + 2) if number not in taken)
