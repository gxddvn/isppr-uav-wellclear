"""
П'ять готових сценаріїв: чотири способи зустрітися й дрон, якому заважають вежа та заборонена зона.

Усі в Києві: його карта йде разом із програмою, тож інтернет не потрібен. У кожному тривога з'являється за перші
пів хвилини, а в радника є безпечний маневр. Хто й де летить, підібрано так, щоб без маневру Well Clear порушувався.
"""

from enum import StrEnum

from omyn.core.world import Aircraft, Kind, Obstacle, ObstacleKind, Place, Scenario
from omyn.data import KYIV


class Demo(StrEnum):
    HEAD_ON = "head_on"
    OVERTAKING = "overtaking"
    CROSSING = "crossing"
    DENSE = "dense"
    TOWER = "tower"


def _aircraft(
    id: str, kind: Kind, x: float, y: float, altitude: float, speed: float, course: float, number: int = 1
) -> Aircraft:
    return Aircraft(id, kind, number, Place(x, y, altitude, course), speed)


HEAD_ON = Scenario(
    (
        _aircraft("wing", Kind.WING, 0, 0, 110, 25, 0),
        _aircraft("plane", Kind.PLANE, 60, 5600, 130, 50, 180),
    ),
    city=KYIV,
)
OVERTAKING = Scenario(
    (
        _aircraft("quad", Kind.QUADCOPTER, 0, 900, 80, 10, 0),
        _aircraft("wing", Kind.WING, 5, 0, 82, 25, 0),
    ),
    city=KYIV,
)
CROSSING = Scenario(
    (
        _aircraft("quad", Kind.QUADCOPTER, 0, 0, 100, 15, 0),
        _aircraft("heli", Kind.HELICOPTER, 4700, 1330, 125, 55, 270),
    ),
    city=KYIV,
)
DENSE = Scenario(
    (
        _aircraft("quad1", Kind.QUADCOPTER, 0, 0, 60, 14, 90, number=1),
        _aircraft("quad2", Kind.QUADCOPTER, 1800, 0, 64, 12, 270, number=2),
        _aircraft("fpv", Kind.FPV, 975, -1500, 62, 22, 0),
        _aircraft("wing", Kind.WING, -700, 250, 95, 25, 98),
        _aircraft("quad3", Kind.QUADCOPTER, 1500, 1300, 112, 12, 180, number=3),
        _aircraft("heli", Kind.HELICOPTER, -2600, 1000, 180, 50, 95),
        _aircraft("plane", Kind.PLANE, 5000, -2500, 300, 55, 300),
    ),
    city=KYIV,
)
TOWER = Scenario(
    (_aircraft("quad", Kind.QUADCOPTER, 0, 0, 70, 14, 0),),
    (
        Obstacle("tower", ObstacleKind.TOWER, 1, 10, 1100, top=100, radius=5),
        Obstacle("zone", ObstacleKind.ZONE, 1, 330, 1150, top=170, radius=220),
    ),
    city=KYIV,
)
DEMOS = {
    Demo.HEAD_ON: HEAD_ON,
    Demo.OVERTAKING: OVERTAKING,
    Demo.CROSSING: CROSSING,
    Demo.DENSE: DENSE,
    Demo.TOWER: TOWER,
}
