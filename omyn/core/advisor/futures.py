"""
Що буде, якщо дрон зробить маневр, а інші щось зроблять у відповідь.

Перевіряємо прогоном уперед: для кожного маневру креслимо справжній шлях апарата, з його розворотом і підйомом, і
міряємо, як близько він пройде від усіх.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from omyn.core import config
from omyn.core.encounter import Apart, Relative, approach, nearness, violates
from omyn.core.motion import Action, Flight, Maneuver, Order, State, draw
from omyn.core.motion.legs import Numbers
from omyn.core.world import Aircraft, Ground, Obstacle

GUESSES = (
    Maneuver(Action.RIGHT, config.GUESS_TURN),
    Maneuver(Action.LEFT, config.GUESS_TURN),
    Maneuver(Action.CLIMB, config.GUESS_CLIMB),
    Maneuver(Action.DESCEND, config.GUESS_CLIMB),
)
TURNED_RIGHT = 1  # стовпчик в Outcome: усі повернули праворуч
# Швидкий відбір. Наші числа: перевірено, що результат той самий, що й без нього
ROUGHLY = 4  # бере кожну четверту мить
ROUGH_ERROR = 0.75  # на стільки зон може помилитися, коли обидва круто повертають
SWERVE = 2 * np.sin(np.radians(config.GUESS_TURN / 2))  # на яку частку шляху такий поворот відводить убік

Rows = NDArray[np.int64]
Nearest = tuple[str, Apart] | None  # з ким і на скільки розійдуться


@dataclass(frozen=True, eq=False, slots=True)
class Outcome:
    """
    Чим скінчиться кожен маневр. Рядок — маневр.

    Стовпчики: інші летять як зараз; усі повернули праворуч, ліворуч, піднялися, спустилися; останній — ті, кому вже
    дали пораду, послухали її, а решта летить як зараз.
    """

    payoff: Numbers  # від 0 до 1; порушення завжди менше за SAFE_PAYOFF
    violated: NDArray[np.bool_]
    zones: Numbers  # найменша відстань, коли інші летять як зараз, у Well Clear
    nearest: tuple[Nearest, ...]  # з ким це буде

    def __or__(self, other: "Outcome") -> "Outcome":
        """Обидві небезпеки разом: з кожної клітинки гірше."""
        pairs = zip(self.zones <= other.zones, self.nearest, other.nearest, strict=True)
        return Outcome(
            np.minimum(self.payoff, other.payoff),
            self.violated | other.violated,
            np.minimum(self.zones, other.zones),
            tuple(mine if first else its for first, mine, its in pairs),
        )


@dataclass(frozen=True, eq=False, slots=True)
class Closest:
    zones: Numbers  # для кожного маневру
    nearest: tuple[Nearest, ...]
    order: Rows  # інші апарати, найближчий перший


class Futures:
    """Прогнози на одну мить польоту. Шляхи інших спільні для всіх, кому радимо, тому рахуємо їх один раз."""

    def __init__(
        self, flight: Flight, obstacles: tuple[Obstacle, ...], ground: Ground, seconds: float = config.FORECAST_S
    ) -> None:
        self._flight, self._ground, self._obstacles, self._seconds = flight, ground, obstacles, seconds
        self._times = np.arange(0, seconds + config.FORECAST_STEP_S / 2, config.FORECAST_STEP_S)
        self._rows = {one.aircraft.id: row for row, one in enumerate(flight.flying)}
        self._states = flight.states()
        self._now = np.array([one.track.places(flight.time + self._times) for one in flight.flying])
        self._guessed: dict[int, Numbers] = {}
        self._advised: dict[int, Numbers] = {}
        self._low, self._high = self._now.min(axis=-1), self._now.max(axis=-1)  # коробка, в якій апарат буде весь час
        self._drones = np.array([one.aircraft.is_drone for one in flight.flying], dtype=bool)
        self._center = np.array([(one.x, one.y, (one.top + one.bottom) / 2) for one in obstacles]).reshape(-1, 3)
        self._size = np.array([(one.radius, (one.top - one.bottom) / 2) for one in obstacles]).reshape(-1, 2)

    # --- дрон, якому радимо ---
    def aircraft(self, id: str) -> tuple[Aircraft, State, float]:
        """Апарат, де він зараз і найменша дозволена там висота разом із запасом."""
        row = self._rows[id]
        now = self._states[row]
        floor = float(self._ground.min_altitude(np.array([now.x]), np.array([now.y]))[0])
        return self._flight.flying[row].aircraft, now, floor + config.MIN_ALTITUDE_MARGIN

    def follow(self, id: str, maneuver: Maneuver) -> None:
        """Цьому дронові вже порадили: наступні мають розійтися з ним і тоді, коли він послухає."""
        row = self._rows[id]
        self._advised[row] = path = self._own(row, [maneuver])[0]
        self._low[row] = np.minimum(self._low[row], path.min(axis=-1))
        self._high[row] = np.maximum(self._high[row], path.max(axis=-1))

    def stays(self, id: str) -> bool:
        """Чи апарат висітиме на місці, скільки бачить прогноз."""
        return id in self._rows and float(np.ptp(self._now[self._rows[id]], axis=-1).max()) <= config.STAYS

    def path(self, id: str, maneuver: Maneuver) -> tuple[tuple[float, float, float], ...]:
        """Де він буде щосекунди, якщо зробить цей маневр: x, y, висота."""
        [own] = self._own(self._rows[id], [maneuver])
        return tuple((float(x), float(y), float(z)) for x, y, z in own.T[:: round(1 / config.FORECAST_STEP_S)])

    def try_out(self, id: str, maneuvers: Sequence[Maneuver], after: float = 0.0) -> Outcome:
        """after — через скільки секунд почати маневр."""
        row = self._rows[id]
        own = self._own(row, maneuvers, after)
        others = self._nearby(row, own)
        closest = self._closest(row, own, others)
        advised = np.array([self._advised.get(other, self._now[other]) for other in others]).reshape(-1, *own.shape[1:])
        likely = others[closest.order[: config.GUESS_FOR]]
        guessed = np.array([self._guesses(other) for other in likely]).reshape(-1, len(GUESSES), *own.shape[1:])
        known, violated = self._meet(row, own, others, [self._now[others], advised])
        unknown, may_violate = self._meet(row, own, likely, list(guessed.swapaxes(0, 1)))
        outcome = Outcome(
            np.column_stack((known[:, 0], unknown, known[:, 1])),
            np.column_stack((violated[:, 0], may_violate, violated[:, 1])),
            closest.zones,
            closest.nearest,
        )
        return outcome | self._pass_obstacles(own)

    def way_back(self, id: str, order: Order, threats: Collection[str]) -> float | None:
        """
        Коли з цього маневру повертатися на маршрут: після того, як усі, від кого тікали, вже пройшли найближчу
        точку, і щойно дорога назад вільна. None — поки не видно, треба спитати пізніше. Щоб бачити й дорогу назад,
        потрібен прогноз на RETURN_SEEN_S.
        """
        row, time = self._rows[id], self._flight.time
        held = self._draw(row, [replace(order, until=None)])
        passed = self._passed(row, held, threats)
        tries = [passed + after for after in config.RETURN_AFTER_S if passed + after <= config.RETURN_WITHIN_S]
        if not tries:
            return None
        own = np.concatenate((held, self._draw(row, [replace(order, until=time + after) for after in tries])))
        others = self._nearby(row, own)
        closest = self._closest(row, own, others)
        _, violated = self._meet(row, own, others, [self._now[others]])
        outcome = Outcome(np.ones(violated.shape), violated, closest.zones, closest.nearest) | self._pass_obstacles(own)
        clear, zones = ~outcome.violated[1:, 0], outcome.zones[1:]
        # Найкраще — не підійти ближче, ніж обіцяла порада. Якщо так не виходить, досить і невеликого запасу
        for enough in (outcome.zones[0] - 1e-3, config.RETURN_ZONES):
            good = clear & (zones >= max(enough, config.RETURN_ZONES))
            if good.any():
                return time + tries[int(np.argmax(good))]
        return None

    # --- шляхи: рядок, вісь, мить ---
    def _own(self, row: int, maneuvers: Sequence[Maneuver], after: float = 0.0) -> Numbers:
        """Рядок — маневр. «Летіти, як летів» — той самий шлях, яким апарат летить зараз."""
        now = self._flight.flying[row].track.state(self._flight.time + after)
        orders = [Order.begin(one, now) for one in maneuvers if one.action is not Action.KEEP]
        drawn = iter(self._draw(row, orders, after))
        return np.array([self._now[row] if one.action is Action.KEEP else next(drawn) for one in maneuvers])

    def _draw(self, row: int, orders: Sequence[Order], after: float = 0.0) -> Numbers:
        track, begin = self._flight.flying[row].track, self._flight.time + after
        aircraft, until = self._flight.flying[row].aircraft, self._flight.time + self._seconds
        now, aim, later = track.state(begin), track.aim(begin), self._times >= after
        paths = np.repeat(self._now[row][None], len(orders), axis=0)  # доки маневр не почався, шлях той самий
        for path, order in zip(paths, orders, strict=True):
            drawn = draw(aircraft, now, begin, aim, order, self._ground, until)
            path[:, later] = drawn.places(self._flight.time + self._times[later])
        return paths

    def _guesses(self, row: int) -> Numbers:
        if row not in self._guessed:
            hangs = self._states[row].speed == 0  # хто висить, той не поверне: полетіти кудись — це вже новий план
            turns = (Action.LEFT, Action.RIGHT)
            guesses = [Maneuver(Action.KEEP) if hangs and one.action in turns else one for one in GUESSES]
            self._guessed[row] = self._own(row, guesses)
        return self._guessed[row]

    # --- інші апарати ---
    def _nearby(self, row: int, own: Numbers) -> Rows:
        """Кого варто перевіряти: хто міг би підійти, навіть якщо відхилиться від свого шляху."""
        low, high = own.min(axis=(0, 2)), own.max(axis=(0, 2))
        radius, height = self._zones(row, np.arange(len(self._now)))
        speeds = np.array([state.speed for state in self._states])
        aside = config.FAR_AWAY * radius + SWERVE * speeds * self._seconds
        spare = np.stack((aside, aside, config.FAR_AWAY * height + config.GUESS_CLIMB), axis=1)
        near = ((self._low - spare <= high) & (self._high + spare >= low)).all(axis=1)
        near[row] = False
        return np.flatnonzero(near)

    def _zones(self, row: int, others: Rows) -> tuple[Numbers, Numbers]:
        small = self._drones[others] & self._drones[row]
        radius = np.where(small, config.WELL_CLEAR_DRONES.radius, config.WELL_CLEAR_MANNED.radius)
        return radius, np.where(small, config.WELL_CLEAR_DRONES.height, config.WELL_CLEAR_MANNED.height)

    def _closest(self, row: int, own: Numbers, others: Rows) -> Closest:
        """З ким дрон розійдеться найближче, коли інші летять як зараз."""
        if not len(others):
            return Closest(np.full(len(own), np.inf), (None,) * len(own), others)
        radius, height = self._zones(row, others)
        rough = self._roughly(own, self._now[others][None], radius, height)[:, 0]
        zones = np.full(rough.shape, np.inf)
        aside, above = np.zeros(zones.shape), np.zeros(zones.shape)
        likely = rough <= rough.min(axis=1, keepdims=True) + ROUGH_ERROR  # хтось із них і є найближчий
        maneuver, other = np.nonzero(likely)
        where = _relative(self._times, self._now[others[other]] - own[maneuver])
        met = approach(where, radius[other], height[other])
        zones[likely], aside[likely], above[likely] = met.zones, met.horizontal, met.vertical
        ids = [self._flight.flying[one].aircraft.id for one in others]
        order = np.argsort(rough.min(axis=0), kind="stable")
        return Closest(zones.min(axis=1), _nearest(ids, zones, aside, above), order)

    def _meet(
        self, row: int, own: Numbers, others: Rows, answers: Sequence[Numbers]
    ) -> tuple[Numbers, NDArray[np.bool_]]:
        """
        Виграш і чи буде порушення: рядок — маневр, стовпчик — що зроблять інші. answers — їхні шляхи в кожному
        випадку: рядок — інший апарат, далі вісь і мить.
        """
        if not len(others):
            return np.ones((len(own), len(answers))), np.zeros((len(own), len(answers)), dtype=bool)
        theirs, (radius, height) = np.stack(answers), self._zones(row, others)
        # Спершу грубо: більшість далеко, і точно рахувати їх не треба
        near = self._roughly(own, theirs, radius, height) < config.SPARE_ZONES + ROUGH_ERROR
        payoff, violated = np.ones(near.shape), np.zeros(near.shape, dtype=bool)
        if near.any():
            maneuver, answer, other = np.nonzero(near)
            where = _relative(self._times, theirs[answer, other] - own[maneuver])
            violated[near] = violates(where, radius[other], height[other])
            payoff[near] = _payoff(
                nearness(where, radius[other], height[other]),
                violated[near],
                np.hypot(np.hypot(where.x, where.y) / radius[other, None], where.z / height[other, None]),
            )
        return payoff.min(axis=2), violated.any(axis=2)

    def _roughly(self, own: Numbers, theirs: Numbers, radius: Numbers, height: Numbers) -> Numbers:
        """Найменша відстань на око: маневр, що зроблять інші, інший апарат."""
        apart = theirs[None, ..., ::ROUGHLY] - own[:, None, None, :, ::ROUGHLY]
        return nearness(_relative(self._times[::ROUGHLY], apart), radius, height)

    # --- перешкоди ---
    def _pass_obstacles(self, own: Numbers) -> Outcome:
        """Перешкоди стоять, хоч що роби, тому стовпчик один. Відстань — до краю."""
        if not self._obstacles:
            nobody = np.full(len(own), np.inf), (None,) * len(own)
            return Outcome(np.ones((len(own), 1)), np.zeros((len(own), 1), dtype=bool), *nobody)
        safe, everywhere = config.WELL_CLEAR_OBSTACLE, np.arange(len(self._obstacles))
        # Спершу на око: досить тих, що поруч, і найближчої для кожного маневру
        rough = self._to_edges(own[..., ::ROUGHLY], everywhere).min(axis=-1)
        some = np.union1d(np.flatnonzero((rough < config.FAR_AWAY).any(axis=0)), rough.argmin(axis=1))
        where, (radius, half) = self._to_obstacles(own, some), self._size[some].T
        violated = violates(where, radius + safe.radius, half + safe.height)
        along = self._to_edges(own, some)
        met = approach(where, radius + safe.radius, half + safe.height)
        aside = np.maximum(met.horizontal - radius, 0)
        above = np.sign(met.vertical) * np.maximum(np.abs(met.vertical) - half, 0)
        zones = np.hypot(aside / safe.radius, above / safe.height)
        return Outcome(
            _payoff(along.min(axis=-1), violated, along).min(axis=1)[:, None],
            violated.any(axis=1)[:, None],
            zones.min(axis=1),
            _nearest([self._obstacles[one].id for one in some], zones, aside, above),
        )

    def _to_obstacles(self, own: Numbers, some: Rows) -> Relative:
        times = self._times if own.shape[-1] == len(self._times) else self._times[::ROUGHLY]
        return _relative(times, self._center[None, some, :, None] - own[:, None])

    def _to_edges(self, own: Numbers, some: Rows) -> Numbers:
        """Відстань до краю перешкоди в кожну мить, у Well Clear."""
        safe, (radius, half), where = config.WELL_CLEAR_OBSTACLE, self._size[some].T, self._to_obstacles(own, some)
        aside = np.maximum(np.hypot(where.x, where.y) - radius[:, None], 0) / safe.radius
        above = np.maximum(np.abs(where.z) - half[:, None], 0) / safe.height
        zones: Numbers = np.hypot(aside, above)
        return zones

    def _passed(self, row: int, held: Numbers, threats: Collection[str]) -> float:
        """Через скільки секунд розминуться з усіма, від кого тікали."""
        times = [0.0]
        others = np.array([self._rows[id] for id in threats if id in self._rows], dtype=int)
        if len(others):
            where = _relative(self._times, self._now[others] - held)
            times += approach(where, *self._zones(row, others)).time.tolist()
        fixed = np.array([number for number, one in enumerate(self._obstacles) if one.id in threats], dtype=int)
        if len(fixed):
            safe, (radius, half) = config.WELL_CLEAR_OBSTACLE, self._size[fixed].T
            met = approach(self._to_obstacles(held, fixed), radius + safe.radius, half + safe.height)
            times += met.time[0].tolist()
        return max(times)


def _relative(times: Numbers, apart: Numbers) -> Relative:
    """З масиву, де останні два виміри — вісь і мить."""
    return Relative(times, apart[..., 0, :], apart[..., 1, :], apart[..., 2, :])


def _nearest(ids: Sequence[str], zones: Numbers, aside: Numbers, above: Numbers) -> tuple[Nearest, ...]:
    return tuple(
        (ids[one], Apart.of(float(aside[row, one]), float(above[row, one])))
        for row, one in enumerate(zones.argmin(axis=1))
    )


def _payoff(zones: Numbers, violated: NDArray[np.bool_], along: Numbers) -> Numbers:
    """
    Виграш однієї зустрічі. Без порушення — від SAFE_PAYOFF до 1, коли запас уже досить великий. З порушенням — не
    більше половини: важить найменша відстань, а з рівних краще те, що швидше розводить.
    """
    spare = np.clip((zones - 1) / (config.SPARE_ZONES - 1), 0, 1)
    worst, usual = np.minimum(zones, 1), np.minimum(along, 1).mean(axis=-1)
    bad = config.WORST_PAYOFF * ((1 - config.WEIGHT_USUAL) * worst + config.WEIGHT_USUAL * usual)
    payoff: Numbers = np.where(violated, bad, config.SAFE_PAYOFF + (1 - config.SAFE_PAYOFF) * spare)
    return payoff
