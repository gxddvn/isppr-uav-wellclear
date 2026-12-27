"""Файли проєкту, міста й налаштування. Поки що тут лише перша сцена."""

from omyn.core.world import Aircraft, AtEnd, Kind, Place, Scenario, Waypoint


def first_scenario() -> Scenario:
    """Сцена, з якою відкривається програма: два дрони облітають свої точки на різній висоті."""
    square = (Waypoint(-250, 250, 60), Waypoint(0, 250, 80), Waypoint(0, 0, 60))
    triangle = (Waypoint(350, 250, 120), Waypoint(-100, 150, 100))
    return Scenario(
        aircraft=(
            Aircraft("a1", Kind.QUADCOPTER, 1, Place(-250, 0, 60, 0), speed=15, route=square, at_end=AtEnd.REPEAT),
            Aircraft("a2", Kind.WING, 1, Place(350, -150, 100, 0), speed=25, route=triangle, at_end=AtEnd.REPEAT),
        )
    )
