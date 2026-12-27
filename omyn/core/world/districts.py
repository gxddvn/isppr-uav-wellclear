"""
Райони міста: де чий і яка над ним мінімальна висота.

Питають про них сотні тисяч точок за секунду польоту, а межа району має тисячі відрізків. Тому місто поділено на
клітинки: усередині району відповідь відома одразу, і лише біля межі рахуємо точно.
"""

import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from numpy.typing import NDArray

from omyn.core.world.scenario import Scenario

Numbers = NDArray[np.float64]
Point = tuple[float, float]

CELL = 100.0  # сторона клітинки, метри
NOWHERE, BORDER = -1, -2  # району немає; тут проходить межа, треба рахувати


@dataclass(frozen=True, slots=True)
class District:
    id: str  # номер межі в OpenStreetMap
    name: str
    contours: tuple[tuple[Point, ...], ...]  # зовнішні контури й дірки, x та y в метрах від центру міста
    name_en: str | None = None


class Districts:
    def __init__(self, districts: tuple[District, ...] = ()) -> None:
        self.all = districts
        self._edges = [_edges(district) for district in districts]

    def at(self, x: Numbers, y: Numbers) -> NDArray[np.int64]:
        """Номер району для кожної точки, NOWHERE — точка поза районами."""
        if not self.all:
            return np.full(np.shape(x), NOWHERE)
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        west, south, cells = self._grid
        column, row = np.floor((x - west) / CELL).astype(int), np.floor((y - south) / CELL).astype(int)
        known = (column >= 0) & (row >= 0) & (column < cells.shape[1]) & (row < cells.shape[0])
        found = np.full(x.shape, NOWHERE)
        found[known] = cells[row[known], column[known]]
        near_border = found == BORDER
        if near_border.any():
            found[near_border] = self._exactly(x[near_border], y[near_border])
        return found

    def _exactly(self, x: Numbers, y: Numbers) -> NDArray[np.int64]:
        found = np.full(x.shape, NOWHERE)
        for number, edges in reversed(list(enumerate(self._edges))):
            found[_inside(edges, x, y)] = number
        return found

    @cached_property
    def _grid(self) -> tuple[float, float, NDArray[np.int64]]:
        """Західний і південний край та район кожної клітинки."""
        corners = np.concatenate([edges[:, :2] for edges in self._edges])
        west, south = np.floor(corners.min(axis=0) / CELL - 1) * CELL
        columns, rows = (np.ceil((corners.max(axis=0) - (west, south)) / CELL) + 1).astype(int)
        cells = np.full((rows, columns), NOWHERE)
        for number, edges in reversed(list(enumerate(self._edges))):
            cells[_filled(edges, west, south, rows, columns)] = number
        for edges in self._edges:
            for row, column in _touched(edges, west, south):
                cells[max(row - 1, 0) : row + 2, max(column - 1, 0) : column + 2] = BORDER
        return float(west), float(south), cells


NO_DISTRICTS = Districts()


class Ground:
    """Мінімальні висоти одного сценарію."""

    def __init__(self, scenario: Scenario, districts: Districts) -> None:
        self._districts = districts
        heights = [scenario.districts.get(district.id, scenario.min_altitude) for district in districts.all]
        self._heights = np.array([*heights, scenario.min_altitude], dtype=float)  # останнє — для NOWHERE, бо це -1
        self._flat = len(set(self._heights.tolist())) == 1
        self.highest_step = float(np.ptp(self._heights))  # на скільки найвищий район вищий за найнижчий

    @staticmethod
    def same(one: Scenario, other: Scenario) -> bool:
        """Чи однакові в обох сценаріях мінімальні висоти."""
        return (one.min_altitude, one.districts) == (other.min_altitude, other.districts)

    def min_altitude(self, x: Numbers, y: Numbers) -> Numbers:
        if self._flat:
            return np.full(np.shape(x), self._heights[-1])
        return self._heights[self._districts.at(x, y)]


def _edges(district: District) -> Numbers:
    """Усі сторони контурів району, рядок — x1, y1, x2, y2."""
    sides = [np.hstack((ring, np.roll(ring, -1, axis=0))) for ring in map(np.array, district.contours)]
    return np.concatenate(sides).astype(float)


def _inside(edges: Numbers, x: Numbers, y: Numbers) -> NDArray[np.bool_]:
    """Точка всередині, коли промінь від неї на схід перетинає непарну кількість сторін. Дірка — теж контур."""
    x1, y1, x2, y2 = edges.T
    crossed = (y1 > y[:, None]) != (y2 > y[:, None])
    with np.errstate(divide="ignore", invalid="ignore"):  # горизонтальну сторону промінь не перетинає
        at = x1 + (x2 - x1) * (y[:, None] - y1) / (y2 - y1)
    odd: NDArray[np.bool_] = np.count_nonzero(crossed & (x[:, None] < at), axis=1) % 2 == 1
    return odd


def _filled(edges: Numbers, west: float, south: float, rows: int, columns: int) -> NDArray[np.bool_]:
    """Клітинки, центр яких у районі: у кожному рядку перетини з межею то вводять у район, то виводять."""
    turns = np.zeros((rows, columns + 1), dtype=int)
    for x1, y1, x2, y2 in edges.tolist():
        if y1 == y2:
            continue
        low, high = sorted((y1, y2))
        for row in range(math.ceil((low - south) / CELL - 0.5), math.ceil((high - south) / CELL - 0.5)):
            x = x1 + (x2 - x1) * (south + (row + 0.5) * CELL - y1) / (y2 - y1)
            turns[row, math.ceil((x - west) / CELL - 0.5)] += 1
    odd: NDArray[np.bool_] = np.cumsum(turns, axis=1)[:, :columns] % 2 == 1
    return odd


def _touched(edges: Numbers, west: float, south: float) -> set[tuple[int, int]]:
    """Клітинки, через які йде межа. Крок менший за клітинку, а сусідні позначить той, хто питає."""
    cells = set()
    for x1, y1, x2, y2 in edges.tolist():
        steps = math.ceil(math.hypot(x2 - x1, y2 - y1) / CELL * 2) + 1
        for step in range(steps + 1):
            x, y = x1 + (x2 - x1) * step / steps, y1 + (y2 - y1) * step / steps
            cells.add((math.floor((y - south) / CELL), math.floor((x - west) / CELL)))
    return cells
