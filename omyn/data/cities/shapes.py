"""
Контури з OpenStreetMap: як скласти їх зі шматків і з чого складається місто.

Координати тут цілі, у кроках по 10 см від центра міста, тому однакові точки справді однакові.
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

Point = tuple[int, int]
Line = Sequence[Point]
Ring = list[Point]  # остання точка не повторює першу

LEAST_COVERED = 0.5  # частини міста мають займати хоча б таку його частку. Наше число


@dataclass(frozen=True, slots=True)
class Shape:
    """Зовнішні контури й дірки. Дірка — теж контур: точка всередині, коли навколо неї непарна кількість контурів."""

    outer: tuple[Ring, ...]
    holes: tuple[Ring, ...] = ()

    @property
    def rings(self) -> tuple[Ring, ...]:
        return self.outer + self.holes

    @property
    def area(self) -> float:
        return sum(map(_area, self.outer)) - sum(map(_area, self.holes))

    def contains(self, x: float, y: float) -> bool:
        return sum(x < at for at in self._crossings(y)) % 2 == 1

    def point_inside(self) -> tuple[float, float]:
        """Точка, яка точно всередині: середина найширшого проміжку посеред найбільшого контуру."""
        heights = [y for _, y in max(self.outer, key=_area)]
        y = (min(heights) + max(heights)) // 2 + 0.5  # між цілими, щоб не влучити у вершину
        crossings = self._crossings(y)
        west, east = max(zip(crossings[::2], crossings[1::2], strict=True), key=lambda gap: gap[1] - gap[0])
        return (west + east) / 2, y

    def _crossings(self, y: float) -> list[float]:
        found = []
        for ring in self.rings:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
                if (y1 > y) != (y2 > y):
                    found.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
        return sorted(found)


@dataclass(frozen=True, slots=True)
class Boundary:
    """Межа адміністративної одиниці."""

    id: str
    name: str
    name_en: str | None
    level: int  # що більше, то дрібніша одиниця. Самі числа в кожній країні свої
    shape: Shape


def closed(lines: Iterable[Line]) -> tuple[Ring, ...]:
    """
    Контури, складені з ліній, які торкаються кінцями. Напрямок ліній буває будь-який.
    Незамкнене пропускаємо: у даних бракує шматка.
    """
    rings = []
    ends: dict[Point, list[int]] = defaultdict(list)  # де починається чи закінчується яка лінія
    parts: dict[int, Line] = {}
    for number, line in enumerate(lines):
        if len(line) < 2:
            continue
        if line[0] == line[-1]:
            rings.append(list(line[:-1]))
            continue
        parts[number] = line
        ends[line[0]].append(number)
        ends[line[-1]].append(number)
    while parts:
        number, line = parts.popitem()
        ring = list(line)
        while ring[0] != ring[-1]:
            following = next((other for other in ends[ring[-1]] if other in parts), None)
            if following is None:
                break
            line = parts.pop(following)
            ring += line[1:] if line[0] == ring[-1] else line[-2::-1]
        else:
            rings.append(ring[:-1])
    return tuple(ring for ring in rings if len(ring) >= 3 and _area(ring))


def parts_of(city: Shape, own_level: int | None, boundaries: Iterable[Boundary]) -> tuple[Boundary, ...]:
    """
    Райони: найбільші частини, на які місто поділено повністю. Рівень у них скрізь різний: у Києва 10, у Кракова 9.
    Не поділено — порожньо.
    """
    whole = city.area
    levels: dict[int, list[Boundary]] = defaultdict(list)
    for one in boundaries:
        if (own_level is None or one.level > own_level) and one.shape.area < whole:
            if city.contains(*one.shape.point_inside()):  # сусідні міста мають із нашим спільну межу
                levels[one.level].append(one)
    for _, parts in sorted(levels.items()):
        if len(parts) > 1 and sum(part.shape.area for part in parts) >= LEAST_COVERED * whole:
            return tuple(sorted(parts, key=lambda part: part.name))
    return ()


def _area(ring: Ring) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True))) / 2
