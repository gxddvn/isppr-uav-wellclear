"""Файли проєкту, міста й налаштування. Поки що тут лише перша сцена."""

from omyn.core.world import Aircraft, Kind, Place, Scenario


def first_scenario() -> Scenario:
    """Сцена, з якою відкривається програма: два апарати кружляють назустріч один одному на різній висоті."""
    return Scenario(
        aircraft=(
            Aircraft("a1", Kind.QUADCOPTER, 1, Place(x=-150, y=0, altitude=60, course=0), speed=15, turn_rate=5.7),
            Aircraft("a2", Kind.WING, 1, Place(x=260, y=0, altitude=100, course=0), speed=25, turn_rate=-5.5),
        )
    )
