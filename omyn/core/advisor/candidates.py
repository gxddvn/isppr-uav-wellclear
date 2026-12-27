"""Які маневри взагалі можливі для цього дрона просто зараз."""

import math
from dataclasses import replace

from omyn.core import config
from omyn.core.motion import Action, Maneuver, State
from omyn.core.world import Aircraft


def candidates(aircraft: Aircraft, now: State, floor: float) -> list[Maneuver]:
    """Перший — летіти, як летів. floor — найменша дозволена висота тут, разом із запасом."""
    limits = aircraft.limits
    ceiling = max(config.CEILING, now.altitude, floor)
    found = [Maneuver(Action.KEEP)]
    for action, room in ((Action.DESCEND, now.altitude - floor), (Action.CLIMB, ceiling - now.altitude)):
        found += [Maneuver(action, metres) for metres in config.CLIMBS if metres <= room]
        spare = room - max((metres for metres in config.CLIMBS if metres <= room), default=0.0)
        if config.SMALLEST_CHANGE <= spare and room < config.CLIMBS[-1]:
            found.append(Maneuver(action, round(room, 1)))  # до самої межі
    if now.speed > 0:
        found += [Maneuver(action, angle) for angle in config.TURNS for action in (Action.RIGHT, Action.LEFT)]
        speeds = {round(min(max(now.speed * part, limits.slowest), limits.fastest), 1) for part in config.SPEEDS}
        speeds.add(limits.fastest)
        for speed in sorted(speeds):
            if speed > 0 and abs(speed - now.speed) >= config.SMALLEST_CHANGE:
                found.append(Maneuver(Action.SLOWER if speed < now.speed else Action.FASTER, speed))
        if aircraft.can_hover:
            found.append(Maneuver(Action.HOVER))
    return found


def escapes(aircraft: Aircraft, now: State) -> list[Maneuver]:
    """Повернути крутіше й заразом розігнатися: коли простіші маневри вже не рятують."""
    if now.speed == 0:
        return []
    fastest = aircraft.limits.fastest
    speeds = (None, fastest) if fastest - now.speed >= config.SMALLEST_CHANGE else (None,)
    turns = [
        Maneuver(action, angle, speed)
        for angle in config.ESCAPE_TURNS
        for action in (Action.RIGHT, Action.LEFT)
        for speed in speeds
    ]
    return [one for one in turns if is_escape(one)]


def is_escape(maneuver: Maneuver) -> bool:
    """Чи з тих, які пробуємо, лише коли простіші не рятують."""
    turn = maneuver.action in (Action.LEFT, Action.RIGHT)
    return maneuver.speed is not None or (turn and maneuver.amount not in config.TURNS)


def within_limits(maneuver: Maneuver, aircraft: Aircraft, now: State, floor: float) -> Maneuver | None:
    """
    Той самий маневр у межах можливого або None, якщо він неможливий. Відповідь оператора приходить трохи згодом, і
    поки він думав, дрон міг опинитися ближче до межі висоти.
    """
    action, amount = maneuver.action, maneuver.amount
    if not math.isfinite(amount):
        return None
    match action:
        case Action.CLIMB | Action.DESCEND:
            ceiling = max(config.CEILING, now.altitude, floor)
            room = ceiling - now.altitude if action is Action.CLIMB else now.altitude - floor
            possible = min(amount, room) >= config.SMALLEST_CHANGE
            return Maneuver(action, min(amount, room)) if possible else None
        case Action.LEFT | Action.RIGHT:
            can = maneuver.speed is None or _can_fly(aircraft, maneuver.speed)
            return maneuver if 0 < amount <= config.LARGEST_TURN and now.speed > 0 and can else None
        case Action.SLOWER | Action.FASTER:
            return maneuver if _can_fly(aircraft, amount) else None
        case Action.HOVER:
            return maneuver if aircraft.can_hover else None
        case Action.KEEP:
            return maneuver


def _can_fly(aircraft: Aircraft, speed: float) -> bool:
    return 0 < speed and aircraft.limits.slowest <= speed <= aircraft.limits.fastest


def cost(maneuver: Maneuver, now: State) -> float:
    """Наскільки маневр заважає польоту. Менша за різницю між «розійшлися» й «порушили»."""
    if maneuver.speed is not None:
        return cost(replace(maneuver, speed=None), now) + config.COST_SPEED * abs(maneuver.speed / now.speed - 1)
    match maneuver.action:
        case Action.DESCEND:
            return config.COST_CLIMB * maneuver.amount
        case Action.CLIMB:
            return config.COST_CLIMB * maneuver.amount + config.COST_UP
        case Action.RIGHT:
            return config.COST_TURN * maneuver.amount
        case Action.LEFT:
            return config.COST_TURN * maneuver.amount + config.COST_LEFT
        case Action.SLOWER | Action.FASTER:
            return config.COST_SPEED * abs(maneuver.amount / now.speed - 1)
        case Action.HOVER:
            return config.COST_HOVER
        case Action.KEEP:
            return 0.0
