"""Те, що не рухається. Для розрахунку кожна перешкода — вертикальний циліндр."""

from dataclasses import dataclass
from enum import StrEnum


class ObstacleKind(StrEnum):
    TOWER = "tower"
    MAST = "mast"
    CRANE = "crane"
    ZONE = "zone"  # заборонена зона
    CYLINDER = "cylinder"  # цих двох у списку моделей немає, вони бувають лише у старих файлах
    SPHERE = "sphere"  # рахуємо як циліндр, у який вона вписана: так безпечніше


@dataclass(frozen=True, slots=True)
class Obstacle:
    id: str
    kind: ObstacleKind
    number: int
    x: float
    y: float
    top: float
    radius: float
    bottom: float = 0.0
    name: str | None = None
