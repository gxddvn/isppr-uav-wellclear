import logging
import math
import os
from os import PathLike

import numpy as np
import pandas as pd

from core import config
from core.features import FEATURES, pair_features
from core.objects import UAV, Obstacle
from core.paths import DATASET_DIR

logger = logging.getLogger(__name__)


def _random_pair(course_diff: float, distance: float, altitude_diff: float | None) -> list[float]:
    """Ознаки БПЛА й літака на такій відстані. Без altitude_diff висота літака теж випадкова."""
    uav, plane = UAV("UAV"), Obstacle("Plane")
    course = np.random.uniform(0, 360)
    uav.rotation[1], plane.rotation[1] = course, course - course_diff
    uav.speed = np.random.uniform(*config.NETWORK_RANGE["speed"])
    plane.speed = np.random.uniform(*config.NETWORK_RANGE["other_speed"])
    uav.altitude = np.random.uniform(*config.NETWORK_RANGE["altitude"])
    if altitude_diff is None:
        plane.altitude = np.random.uniform(*config.NETWORK_RANGE["other_altitude"])
    else:
        plane.altitude = uav.altitude - altitude_diff
    above = uav.altitude - plane.altitude
    uav.position[1], plane.position[1] = uav.altitude, plane.altitude
    plane.position[2] = math.sqrt(max(distance**2 - above**2, 0.0))
    return pair_features(uav, plane)


def generate_synthetic_dataset(
    num_samples: int = 10000, danger_ratio: float = 0.3, output_dir: str | PathLike[str] = DATASET_DIR
) -> pd.DataFrame:
    os.makedirs(output_dir, exist_ok=True)

    data = []
    num_danger = int(num_samples * danger_ratio)
    num_safe = num_samples - num_danger

    for _ in range(num_safe):
        row = _random_pair(
            course_diff=np.random.uniform(0, 360),
            distance=np.random.uniform(500, 5000),
            altitude_diff=None,
        )
        distance, alt_diff, heading_diff = (
            row[FEATURES.index(n)] for n in ("distance", "altitude_diff", "course_diff")
        )
        collision_risk = np.clip(
            0.2 * (1 - distance / 5000) + 0.3 * (1 - abs(heading_diff) / 180) + 0.3 * (1 - abs(alt_diff) / 500), 0, 0.3
        )
        data.append([*row, collision_risk])

    for _ in range(num_danger):
        row = _random_pair(
            course_diff=np.random.uniform(-30, 30),
            distance=np.random.uniform(50, 300),
            altitude_diff=np.random.uniform(-20, 20),
        )
        distance, alt_diff, heading_diff = (
            row[FEATURES.index(n)] for n in ("distance", "altitude_diff", "course_diff")
        )
        collision_risk = np.clip(
            0.5 + 0.5 * (1 - distance / 300) + 0.2 * (1 - abs(heading_diff) / 30) + 0.2 * (1 - abs(alt_diff) / 20), 0, 1
        )
        data.append([*row, collision_risk])

    df = pd.DataFrame(data, columns=[*FEATURES, "collision_risk"])

    output_path = os.path.join(output_dir, "synthetic_dataset.csv")
    df.to_csv(output_path, index=False)
    logger.info("Згенеровано рядків: %d, файл %s", num_samples, output_path)

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    generate_synthetic_dataset()
