"""
Висота вздовж шляху.

Апарат тримається висоти з плану настільки, наскільки дозволяють його підйом і спуск. А дрон ще й не опускається нижче
за мінімальну висоту району із запасом: перед вищим районом починає підйом завчасно.
"""

import numpy as np

from omyn.core import config
from omyn.core.config import Limits
from omyn.core.motion.legs import Numbers


def climb(altitude: float, times: Numbers, wanted: Numbers, floor: Numbers, limits: Limits) -> Numbers:
    """
    Висота в кожну з цих митей, перша — altitude.

    wanted — висота за планом, floor — найменша дозволена там, де апарат тоді буде.
    """
    # на проміжку між митями діє більша з двох меж: де саме між ними межа району, ми не знаємо
    ahead = np.maximum(floor, np.append(floor[1:], floor[-1]))
    around = np.maximum(ahead, np.insert(floor[:-1], 0, floor[0]))
    # щоб до миті t бути на висоті h, зараз треба бути не нижче за h мінус те, що встигнемо набрати
    needed = np.maximum.accumulate((around - limits.climb * times)[::-1])[::-1] + limits.climb * times

    goals, seconds = np.maximum(wanted, needed), np.diff(times)
    change = np.diff(goals)
    if (
        goals[0] == altitude
        and (change <= limits.climb * seconds).all()
        and (change >= -limits.descent * seconds).all()
    ):
        return goals
    altitudes = [altitude]
    for goal, passed in zip(goals[1:].tolist(), seconds.tolist(), strict=True):
        last = altitudes[-1]
        altitudes.append(min(max(goal, last - limits.descent * passed), last + limits.climb * passed))
    return np.array(altitudes)


def grid(begin: float, end: float, extra: list[float]) -> Numbers:
    """Миті від begin до end кожні FORECAST_STEP_S, і ще ті, де план міняється."""
    step = config.FORECAST_STEP_S
    regular = np.arange(np.floor(begin / step) + 1, np.ceil(end / step)) * step
    inside = [time for time in extra if begin < time < end]
    times: Numbers = np.unique(np.concatenate(([begin], regular, inside, [end])))
    return times


def corners(times: Numbers, altitudes: Numbers) -> tuple[Numbers, Numbers]:
    """Та сама ламана без зайвих точок на прямих відрізках."""
    if len(times) <= 2:
        return times, altitudes
    slope = np.diff(altitudes) / np.diff(times)
    turns = np.concatenate(([True], np.abs(np.diff(slope)) > 1e-7, [True]))
    return times[turns], altitudes[turns]
