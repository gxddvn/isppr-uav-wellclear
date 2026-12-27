"""
Градуси й метри. Карта пласка: метри рахуємо від центра міста, x на схід, y на північ.

Скільки метрів у градусі, беремо для широти центра за еліпсоїдом WGS 84. Що далі від центра, то більша похибка: за
30 км на північ відстані вздовж паралелі хибні на 0,6 %. Апаратам це не заважає: дороги й райони стоять на тій самій
пласкій карті.
"""

import math
from dataclasses import dataclass

EQUATOR = 6_378_137.0  # великий радіус WGS 84, метри
FLATNESS = 0.00669437999014  # квадрат ексцентриситету WGS 84


@dataclass(frozen=True, slots=True)
class Projection:
    latitude: float  # центр
    longitude: float

    @property
    def metres(self) -> tuple[float, float]:
        """Скільки метрів у градусі довготи й широти біля центра."""
        angle = math.radians(self.latitude)
        bend = 1 - FLATNESS * math.sin(angle) ** 2
        east = EQUATOR * math.cos(angle) / math.sqrt(bend)
        north = EQUATOR * (1 - FLATNESS) / bend**1.5
        return math.radians(east), math.radians(north)

    def to_metres(self, latitude: float, longitude: float) -> tuple[float, float]:
        east, north = self.metres
        return (longitude - self.longitude) * east, (latitude - self.latitude) * north

    def to_degrees(self, x: float, y: float) -> tuple[float, float]:
        """Широта й довгота."""
        east, north = self.metres
        return self.latitude + y / north, self.longitude + x / east
