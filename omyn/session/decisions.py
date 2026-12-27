"""
Поради в польоті: кому радимо, що відповів оператор і коли програма маневрує сама.

Радимо кожному дронові, якому загрожує порушення Well Clear. Після маневру він сам повертається на маршрут, щойно
загрози минуть і дорога назад вільна.
"""

from collections.abc import Collection
from dataclasses import replace

from omyn.core import config, motion
from omyn.core.advisor import Futures, Rule, advise, can_wait, rule_for, within_limits
from omyn.core.alerts import Level, level_of
from omyn.core.encounter import Encounter, Meeting
from omyn.core.motion import Action, Flight, Flying, Maneuver, Order
from omyn.core.risk import assess
from omyn.core.world import Control, Ground, Scenario
from omyn.session.commands import Refusal, Refused
from omyn.session.situation import Proposal, Situation
from omyn.session.updates import By, Event, EventCode

ADVISE_EVERY = round(config.ADVISE_EVERY_S / config.STEP_S)  # кроків
KEEP = Maneuver(Action.KEEP)


def decide(now: Situation, scenario: Scenario, ground: Ground, all_at_once: bool = False) -> Situation:
    """
    Оновити поради, а коли оператор мовчить надто довго, зробити маневр. all_at_once — не ділити роботу на кілька
    разів: на паузі наступного разу може й не бути.
    """
    now = _look_for_way_back(now, scenario, ground)
    declined = _still_declined(now)
    threats = {id: met for id, met in _threats(now).items() if id not in declined}
    proposals = {id: now.proposals[id] for id in threats if id in now.proposals}
    now = replace(now, proposals=proposals, declined=declined)
    if not threats:
        return now

    turn = threats if all_at_once else _most_urgent(now, threats)
    futures = Futures(now.flight, scenario.obstacles, ground)
    asked: list[str] = []
    rules = {id: _rule(now, id, met) for id, met in threats.items()}
    # По черзі: порада кожному зважає на поради попереднім. Перші — ті, хто за правилами поступається: коли вони
    # відвернуть, іншим, може, вже нічого не загрожуватиме
    for one in sorted(now.flight.flying, key=lambda one: rules.get(one.aircraft.id) is None):
        id = one.aircraft.id
        if id in turn and id in threats:
            proposal = _propose(futures, one, now, threats, scenario.control, rules[id])
            now = replace(now, proposals={**now.proposals, id: proposal})
            if _overdue(proposal, now.flight.time):
                now = _carry_out(now, scenario, ground, id, proposal.advice.best, By.PROGRAM)
                # Він летить інакше: комусь тепер, може, вже нічого не загрожує, а комусь треба інший маневр
                threats = {id: met for id, met in _threats(now).items() if id not in declined}
                futures = Futures(now.flight, scenario.obstacles, ground)
                for before in asked:
                    if before in now.proposals:
                        futures.follow(before, now.proposals[before].advice.best)
        if id in now.proposals:
            futures.follow(id, now.proposals[id].advice.best)
            asked.append(id)
    return now


def follow(now: Situation, scenario: Scenario, ground: Ground, id: str, maneuver: Maneuver) -> Situation:
    """Оператор прийняв пораду або обрав інший маневр."""
    if id not in now.proposals:
        raise Refused(Refusal.NO_ADVICE)
    if maneuver.action is Action.KEEP:
        return decline(now, id)
    aircraft, state, floor = Futures(now.flight, scenario.obstacles, ground).aircraft(id)
    possible = within_limits(maneuver, aircraft, state, floor)
    if possible is None:
        raise Refused(Refusal.CANNOT_MANEUVER)
    return decide(_carry_out(now, scenario, ground, id, possible, By.OPERATOR), scenario, ground, all_at_once=True)


def decline(now: Situation, id: str) -> Situation:
    """Сховати пораду, доки загроза не стане більшою або не виникне знову."""
    if id not in now.proposals:
        raise Refused(Refusal.NO_ADVICE)
    seen = {pair: alert.level for pair, alert in now.alerts.items() if id in pair}
    now = replace(
        now,
        proposals={other: proposal for other, proposal in now.proposals.items() if other != id},
        declined={**now.declined, id: seen},
    )
    return now.tell(Event(round(now.flight.time, 2), EventCode.DECLINE, id, by=By.OPERATOR))


def _carry_out(now: Situation, scenario: Scenario, ground: Ground, id: str, maneuver: Maneuver, by: By) -> Situation:
    flight, others = now.flight, {other for pair in now.alerts if id in pair for other in pair if other != id}
    [one] = [one for one in flight.flying if one.aircraft.id == id]
    order = Order.begin(maneuver, one.track.state(flight.time))
    until = _far(flight, scenario, ground).way_back(id, order, others)
    now = _flying_otherwise(now, ground, one, replace(order, until=until))
    now = now.tell(Event(round(flight.time, 2), EventCode.MANEUVER, id, maneuver=maneuver, by=by))
    now = now.look_anew(scenario, id)
    left = _threats(now).keys() - {id}
    return replace(now, proposals={one: proposal for one, proposal in now.proposals.items() if one in left})


def _look_for_way_back(now: Situation, scenario: Scenario, ground: Ground) -> Situation:
    """Хто маневрує, але ще не знає, коли повертатися, шукає знову."""
    for one in now.flight.flying:
        order = one.track.order
        if order is not None and order.until is None:
            until = _far(now.flight, scenario, ground).way_back(one.aircraft.id, order, ())
            if until is not None:
                now = _flying_otherwise(now, ground, one, replace(order, until=until))
    return now


def _far(flight: Flight, scenario: Scenario, ground: Ground) -> Futures:
    return Futures(flight, scenario.obstacles, ground, config.RETURN_SEEN_S)


def _flying_otherwise(now: Situation, ground: Ground, one: Flying, order: Order) -> Situation:
    other = motion.replan(one, now.flight.time, ground, order)
    return replace(now, flight=now.flight.with_other(other))


def _propose(
    futures: Futures,
    one: Flying,
    now: Situation,
    threats: dict[str, list[Encounter]],
    control: Control,
    rule: Rule | None,
) -> Proposal:
    id, time = one.aircraft.id, now.flight.time
    mine, before = threats[id], now.proposals.get(id)
    maneuver = before.advice.best if before else KEEP if one.order(time) else None
    waiting_helps = not any(_stays(met, id, futures) for met in mine)
    risk = max(assess(met).value for met in mine)
    advice = advise(futures, id, risk, waiting_helps, maneuver, rule)
    act_at = None
    if control is Control.ACT:
        danger = max(level_of(met).rank for met in mine) >= Level.DANGER.rank
        act_at = time + (config.SILENCE_DANGER_S if danger else config.SILENCE_WARNING_S)
        if before and before.act_at is not None:
            act_at = min(act_at, before.act_at)
        # Наступного разу черга дійде сюди не одразу, якщо загроза в багатьох
        again = (len(threats) // config.ADVISE_AT_ONCE + 1) * config.ADVISE_EVERY_S
        if act_at > time and not can_wait(futures, advice, waiting_helps, again):
            act_at = time
    return Proposal(advice, futures.path(id, advice.best), now.flight.step, act_at)


def _rule(now: Situation, id: str, threats: list[Encounter]) -> Rule | None:
    """Чого правила польотів вимагають від дрона щодо найближчої з його загроз."""
    met = min(threats, key=lambda met: met.violation_in or 0.0)
    flying = {one.aircraft.id: one for one in now.flight.flying}
    other = flying.get(met.other if met.one == id else met.one)
    if other is None:
        return None
    then = now.flight.time + met.closest_in
    return rule_for(met.meeting, flying[id].track.state(then), other.track.state(then), not other.aircraft.is_drone)


def _overdue(proposal: Proposal, time: float) -> bool:
    """Оператор мовчить надто довго, і програма має маневрувати сама."""
    return proposal.act_at is not None and proposal.act_at <= time and proposal.advice.best.action is not Action.KEEP


def _stays(met: Encounter, id: str, futures: Futures) -> bool:
    """Чи загроза стоїть на місці: перечекати її не вийде."""
    return met.meeting in (Meeting.OBSTACLE, Meeting.ZONE) or futures.stays(met.other if met.one == id else met.one)


def _threats(now: Situation) -> dict[str, list[Encounter]]:
    """Кожен дрон, якому загрожує порушення, і з ким. Те, що лише дотримує рівень, поради не потребує."""
    met = [alert.encounter for alert in now.alerts.values() if level_of(alert.encounter) is not Level.CALM]
    drones = [one.aircraft.id for one in now.flight.flying if one.aircraft.is_drone]
    threats = {id: [one for one in met if id in (one.one, one.other)] for id in drones}
    return {id: some for id, some in threats.items() if some}


def _still_declined(now: Situation) -> dict[str, dict[tuple[str, str], Level]]:
    """Відмова діє, доки всі загрози ті самі й не більші, ніж тоді."""
    declined = {}
    for id, seen in now.declined.items():
        alerts = {pair: alert.level for pair, alert in now.alerts.items() if id in pair}
        if alerts and all(pair in seen and level.rank <= seen[pair].rank for pair, level in alerts.items()):
            declined[id] = {pair: seen[pair] for pair in alerts}
    return declined


def _most_urgent(now: Situation, threats: dict[str, list[Encounter]]) -> Collection[str]:
    """
    Кому рахувати пораду зараз: усім одразу довго. Спершу ті, хто її ще не має або вже мав би маневрувати, і що
    ближче порушення, то раніше. Далі ті, чия порада найстаріша.
    """

    def order(id: str) -> tuple[bool, float]:
        proposal = now.proposals.get(id)
        if proposal is None or _overdue(proposal, now.flight.time):
            return False, min(met.violation_in or 0.0 for met in threats[id])
        return True, proposal.step

    waiting = [id for id in threats if id not in now.proposals or now.proposals[id].step < now.flight.step]
    return sorted(waiting, key=order)[: config.ADVISE_AT_ONCE]
