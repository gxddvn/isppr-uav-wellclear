"""З чого починається програма. Окремо від вікна, щоб перевіряти там, де вікна не відкрити."""

import logging

from omyn.core.world import NO_DISTRICTS, Districts, Scenario
from omyn.data import KYIV, first_scenario
from omyn.data.cities import Cities
from omyn.data.project import moved_to

logger = logging.getLogger(__name__)


def first_scene(cities: Cities) -> tuple[Scenario, Districts]:
    """Сцена в Києві. Він іде разом із програмою, тому інтернет не потрібен."""
    kyiv = cities.find(KYIV.id)
    if kyiv is None:
        logger.warning("Карти Києва немає, летимо без районів")
        return first_scenario(), NO_DISTRICTS
    return moved_to(kyiv.info.city, first_scenario()), Districts(kyiv.info.districts)
