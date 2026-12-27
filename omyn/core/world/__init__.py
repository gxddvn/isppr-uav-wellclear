"""
Що є на сцені: апарати, перешкоди, райони й сценарій, який із них складається.

Усе незмінне: дія людини створює новий сценарій, а старий лишається для «Скасувати».
"""

from omyn.core.world.aircraft import DRONES, LIMITS, Aircraft, AtEnd, Kind, Place, Waypoint
from omyn.core.world.districts import NO_DISTRICTS, District, Districts, Ground
from omyn.core.world.obstacle import Obstacle, ObstacleKind
from omyn.core.world.rules import Fault, FaultCode, find_fault
from omyn.core.world.scenario import City, Control, Scenario

__all__ = [
    "DRONES",
    "LIMITS",
    "NO_DISTRICTS",
    "Aircraft",
    "AtEnd",
    "City",
    "Control",
    "District",
    "Districts",
    "Fault",
    "FaultCode",
    "Ground",
    "Kind",
    "Obstacle",
    "ObstacleKind",
    "Place",
    "Scenario",
    "Waypoint",
    "find_fault",
]
