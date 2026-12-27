"""Пам'ять сесії: знімки польоту для перемотки й попередні сцени для «Скасувати»."""

import math
from bisect import bisect_right
from collections import deque
from dataclasses import dataclass, replace

from omyn.core import config
from omyn.core.world import Scenario
from omyn.session.situation import Situation

SECOND = round(1 / config.STEP_S)  # кроків


@dataclass(frozen=True, slots=True)
class Moment:
    """Мить польоту разом зі сценарієм, який тоді був: після неї його могли змінити."""

    now: Situation
    scenario: Scenario

    @property
    def step(self) -> int:
        return self.now.flight.step


class Record:
    """Записаний політ: по знімку на кожну секунду. Самі шляхи в знімках спільні, тому пам'яті треба мало."""

    def __init__(self) -> None:
        self._moments: deque[Moment] = deque()

    def add(self, moment: Moment) -> None:
        """Записати мить. Те, що було записано далі за неї, забувається: політ пішов іншим шляхом."""
        self.forget_after(moment.step)
        if self._moments and self._moments[-1].step == moment.step:
            self._moments.pop()
        self._moments.append(moment)
        while self._moments[0].step < moment.step - config.REMEMBERED_S * SECOND:
            self._moments.popleft()

    def districts_were_unknown(self) -> None:
        """Карти міста досі не було, тож у записаних шляхах немає висот районів, хоч сценарій їх і задає."""
        self._moments = deque(replace(one, scenario=replace(one.scenario, districts={})) for one in self._moments)

    def forget_after(self, step: int) -> None:
        while self._moments and self._moments[-1].step > step:
            self._moments.pop()

    def at(self, time: float) -> Moment | None:
        """Остання записана мить, не пізніша за цю."""
        if not self._moments or not math.isfinite(time):
            return None
        step = round(time / config.STEP_S)
        if not self._moments[0].step <= step <= self._moments[-1].step:
            return None
        return self._moments[bisect_right(self._moments, step, key=lambda moment: moment.step) - 1]

    @property
    def range(self) -> tuple[float, float]:
        """Від якої й до якої секунди можна перемотати."""
        if not self._moments:
            return 0.0, 0.0
        return self._moments[0].now.flight.time, self._moments[-1].now.flight.time


@dataclass(frozen=True, slots=True)
class Past:
    """Якою була сцена до правки."""

    scenario: Scenario
    now: Situation
    pause: int  # на якій зупинці це було: коли політ пішов далі, повернути можна лише сценарій
    only_flight: bool  # правка не чіпала сценарію: пересунули апарат на паузі


class Edits:
    """Правки, які можна скасувати й повернути."""

    def __init__(self) -> None:
        self._done: list[Past] = []
        self._undone: list[Past] = []

    @property
    def can_undo(self) -> bool:
        return bool(self._done)

    @property
    def can_redo(self) -> bool:
        return bool(self._undone)

    def add(self, past: Past) -> None:
        self._done.append(past)
        self._undone.clear()

    def back(self, scenario: Scenario, now: Situation, pause: int) -> Past:
        """Що повернути. Теперішня сцена стає тією, яку поверне «Повернути»."""
        past = self._done.pop()
        self._undone.append(Past(scenario, now, pause, past.only_flight))
        return past

    def forth(self, scenario: Scenario, now: Situation, pause: int) -> Past:
        past = self._undone.pop()
        self._done.append(Past(scenario, now, pause, past.only_flight))
        return past

    def fly_on(self) -> None:
        """Політ пішов далі: пересунутий на паузі апарат тепер повертає лише «Стоп» або перемотка."""
        self._done = [past for past in self._done if not past.only_flight]
        self._undone = [past for past in self._undone if not past.only_flight]

    def set_control(self, scenario: Scenario) -> None:
        """
        У польоті перемикач — не правка: скасування інших правок не має його перекидати. scenario — уже з новим
        перемикачем. Правок, які міняли лише його, після цього немає: скасувати їх означало б нічого не зробити.
        """
        for pasts in (self._done, self._undone):
            following, kept = scenario, []
            for past in reversed(pasts):
                before = replace(past.scenario, control=scenario.control)
                if before != following:
                    kept.append(replace(past, scenario=before))
                following = before
            pasts[:] = reversed(kept)
