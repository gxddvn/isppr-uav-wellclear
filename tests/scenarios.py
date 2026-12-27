"""П'ять готових сценаріїв з UW-DOC-005. Метри від точки сцени: x на схід, y на північ."""

from omyn.core.world import Aircraft, Kind, Obstacle, ObstacleKind, Place, Scenario


def _aircraft(id: str, kind: Kind, x: float, y: float, altitude: float, speed: float, course: float) -> Aircraft:
    return Aircraft(id, kind, 1, Place(x, y, altitude, course), speed)


HEAD_ON = Scenario(
    (
        _aircraft("wing", Kind.WING, 0, 0, 110, 25, 0),
        _aircraft("plane", Kind.PLANE, 60, 5600, 130, 50, 180),
    )
)
OVERTAKING = Scenario(
    (
        _aircraft("quad", Kind.QUADCOPTER, 0, 900, 80, 10, 0),
        _aircraft("wing", Kind.WING, 5, 0, 82, 25, 0),
    )
)
CROSSING = Scenario(
    (
        _aircraft("quad", Kind.QUADCOPTER, 0, 0, 100, 15, 0),
        _aircraft("heli", Kind.HELICOPTER, 4700, 1330, 125, 55, 270),
    )
)
DENSE = Scenario(
    (
        _aircraft("quad1", Kind.QUADCOPTER, 0, 0, 60, 14, 90),
        _aircraft("quad2", Kind.QUADCOPTER, 1800, 0, 64, 12, 270),
        _aircraft("fpv", Kind.FPV, 975, -1500, 62, 22, 0),
        _aircraft("wing", Kind.WING, -700, 250, 95, 25, 98),
        _aircraft("quad3", Kind.QUADCOPTER, 1500, 1300, 112, 12, 180),
        _aircraft("heli", Kind.HELICOPTER, -2600, 1000, 180, 50, 95),
        _aircraft("plane", Kind.PLANE, 5000, -2500, 300, 55, 300),
    )
)
TOWER = Scenario(
    (_aircraft("quad", Kind.QUADCOPTER, 0, 0, 70, 14, 0),),
    (
        Obstacle("tower", ObstacleKind.TOWER, 1, 10, 1100, top=100, radius=5),
        Obstacle("zone", ObstacleKind.ZONE, 1, 330, 1150, top=170, radius=220),
    ),
)
DEMOS = {"head_on": HEAD_ON, "overtaking": OVERTAKING, "crossing": CROSSING, "dense": DENSE, "tower": TOWER}
