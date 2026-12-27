"""
Порада: який маневр обрати.

Правило одне й для поради людині, й для програми, коли вона маневрує сама. Маневри, які порушують Well Clear, коли
інші летять як зараз або слухають своїх порад, відкидаємо, якщо є кращі. З решти обирає критерій: що більший ризик,
то обережніший. Ціна маневру віднімається, але в небезпеці вона важить менше.
"""

from dataclasses import dataclass

import numpy as np

from omyn.core import config
from omyn.core.advisor.candidates import candidates, cost
from omyn.core.advisor.criteria import Criterion, judge
from omyn.core.advisor.futures import Futures
from omyn.core.encounter import Apart
from omyn.core.motion import Action, Maneuver


@dataclass(frozen=True, slots=True)
class Option:
    maneuver: Maneuver
    score: float  # оцінка за критерієм: більше — краще. Порівнювати можна лише варіанти однієї поради
    safe: bool  # Well Clear не порушиться, якщо інші летітимуть як зараз
    other: str | None  # від кого тоді пройде найближче; None — поруч нікого
    closest: Apart | None  # на скільки розійдуться


@dataclass(frozen=True, slots=True)
class Advice:
    id: str  # кому
    criterion: Criterion
    risk: float
    options: tuple[Option, ...]  # найкращий варіант кожної дії; перший радимо

    @property
    def best(self) -> Maneuver:
        return self.options[0].maneuver


def can_wait(futures: Futures, advice: Advice, waiting_helps: bool, seconds: float) -> bool:
    """
    Чи лишиться за стільки секунд хоч один безпечний маневр. Якщо його немає вже зараз, поспішати нікуди: гірше
    однаково, а порада ще може змінитися.
    """
    if not any(option.safe for option in advice.options):
        return True
    outcome = futures.try_out(advice.id, _tried(futures, advice.id, waiting_helps), seconds)
    return not bool(outcome.violated[:, 0].all())


def _tried(futures: Futures, id: str, waiting_helps: bool) -> list[Maneuver]:
    tried = candidates(*futures.aircraft(id))
    return [one for one in tried if waiting_helps or one.action not in (Action.HOVER, Action.SLOWER)]


def advise(futures: Futures, id: str, risk: float, waiting_helps: bool, before: Maneuver | None = None) -> Advice:
    """
    Порада одному дронові. waiting_helps — чи загроза мине, якщо перечекати: перешкода нікуди не дінеться.
    before — що радили перед цим: доки інше не стало помітно кращим, порада не міняється.
    """
    _, now, _ = futures.aircraft(id)
    tried = _tried(futures, id, waiting_helps)
    outcome = futures.try_out(id, tried)
    criterion, scores = judge(outcome.payoff, risk, config.SAFE_PAYOFF)
    scores = scores - np.array([cost(one, now) for one in tried]) * (1 - risk)
    safe = ~outcome.violated[:, 0]  # коли інші летять як зараз
    agreed = safe & ~outcome.violated[:, -1]  # і коли вони послухають своїх порад
    allowed = next(kept for kept in (agreed, safe, np.ones(len(tried), dtype=bool)) if kept.any())

    ranked = sorted(range(len(tried)), key=lambda one: (not allowed[one], -scores[one]))
    best = ranked[0]
    if before in tried:
        same = tried.index(before)
        if allowed[same] and scores[same] >= scores[best] - config.CLEARLY_BETTER:
            best = same
    order = [best, *(one for one in ranked if one != best)]
    first = {tried[one].action: one for one in reversed(order)}  # найкращий варіант кожної дії
    options = []
    for one in order:
        if first[tried[one].action] != one:
            continue
        other, closest = outcome.nearest[one] or (None, None)
        options.append(Option(tried[one], float(scores[one]), bool(safe[one]), other, closest))
    return Advice(id, criterion, risk, tuple(options))
