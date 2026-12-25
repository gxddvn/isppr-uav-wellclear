"""
Навчальні дані для нейромережі: зустрічі БПЛА з іншим апаратом і чим вони закінчилися.

    python -m core.data_generator

Кожну зустріч програма пролітає за тим самим законом руху, що й політ на сцені. БПЛА летить прямо, а інший апарат
може трохи повернути чи змінити висоту: про це мережа не знає, як не знає й оператор. Мітка 1 — за час прогнозу
апарати зблизилися до червоної зони, 0 — ні.

У репозиторії цих файлів немає: вони щоразу виходять однакові, тому їх створює команда.
"""

import logging
import math
from os import PathLike
from pathlib import Path

import numpy as np

from core import config, motion
from core.features import FEATURES, pair_features
from core.objects import UAV, Obstacle, SceneObject
from core.paths import CHECK_DATA_PATH, TRAINING_DATA_PATH

logger = logging.getLogger(__name__)

LABEL = "danger"

# seed у кожного файлу свій: на зустрічах для перевірки мережу не вчили
DATASETS = {TRAINING_DATA_PATH: (40_000, 1), CHECK_DATA_PATH: (10_000, 2)}


def random_encounter(rng: np.random.Generator) -> tuple[UAV, Obstacle]:
    """Половина зустрічей випадкові, друга половина йде до зближення: інакше небезпечних були б одиниці."""
    ranges = config.NETWORK_RANGE
    uav, other = UAV("UAV"), Obstacle("Plane")
    uav.speed, other.speed = rng.uniform(*ranges["speed"]), rng.uniform(*ranges["other_speed"])
    uav.rotation[1], other.rotation[1] = rng.uniform(0, 360, size=2)

    aside, towards = rng.uniform(0, 360), np.zeros(2)
    if rng.random() < 0.5:
        distance, most_above = rng.uniform(*ranges["distance"]), ranges["altitude_diff"][1]
    else:
        # найближче будуть через стільки секунд і на такій відстані, якщо обидва летітимуть прямо
        seconds = rng.uniform(0, config.FORECAST_S)
        distance, most_above = rng.uniform(0, config.ZONE_RADIUS["yellow"]), config.ZONE_RADIUS["yellow"]
        towards = (motion.velocity(uav, uav.course) - motion.velocity(other, other.course)) * seconds
    x, z = towards + np.array([math.sin(math.radians(aside)), math.cos(math.radians(aside))]) * distance

    uav.altitude = rng.uniform(*ranges["altitude"])
    other.altitude = float(np.clip(uav.altitude + rng.uniform(-most_above, most_above), *ranges["other_altitude"]))
    uav.position[:] = 0.0, uav.altitude, 0.0
    other.position[:] = float(x), other.altitude, float(z)
    return uav, other


def ends_in_danger(uav: SceneObject, other: SceneObject, rng: np.random.Generator) -> bool:
    """Пролітає зустріч. Інший апарат робить щось у тих самих межах, у яких його рух припускає порада маневру."""
    other.turn = rng.uniform(-config.GUESS_TURN, config.GUESS_TURN)
    other.target_altitude = other.altitude + rng.uniform(-config.GUESS_CLIMB, config.GUESS_CLIMB)
    seconds = np.arange(0.0, config.FORECAST_S + config.STEP_S, config.STEP_S)
    distance = other.surface_distance(motion.path(uav, seconds) - motion.path(other, seconds))
    return bool(distance.min() <= config.ZONE_RADIUS["red"])


def generate(count: int, seed: int) -> np.ndarray:
    """Рядок — зустріч: ознаки в порядку FEATURES, остання колонка — мітка. Той самий seed дає ті самі зустрічі."""
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(count):
        uav, other = random_encounter(rng)
        features = pair_features(uav, other)  # до прогону: як апарати летіли, коли мережу спитали б
        rows.append([*features, ends_in_danger(uav, other, rng)])
    return np.array(rows)


def save(rows: np.ndarray, path: str | PathLike[str]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    formats = ["%.2f"] * len(FEATURES) + ["%d"]
    header = ",".join([*FEATURES, LABEL])
    unfinished = Path(path).with_suffix(".tmp")  # якщо запис перервуть, навчання не візьме половину даних за всі
    np.savetxt(unfinished, rows, fmt=formats, delimiter=",", header=header, comments="", newline="\n", encoding="utf-8")
    unfinished.replace(path)


def load(path: str | PathLike[str]) -> tuple[np.ndarray, np.ndarray]:
    """Ознаки й мітки з файлу."""
    with open(path, encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        rows = np.loadtxt(f, delimiter=",", ndmin=2)
    if header != [*FEATURES, LABEL]:
        raise ValueError(f"{path}: інші ознаки, ніж у core/features.py. Створіть дані заново")
    return rows[:, :-1], rows[:, -1]


def create(path: Path) -> None:
    """Створює один із файлів DATASETS."""
    count, seed = DATASETS[path]
    rows = generate(count, seed)
    save(rows, path)
    logger.info("%s: зустрічей %d, небезпечних %.1f %%", path.name, count, rows[:, -1].mean() * 100)


def open_or_create(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Те саме, що load, але якщо файлу ще немає, спершу створює його."""
    if not path.exists():
        create(path)
    return load(path)


def main() -> None:
    for path in DATASETS:
        create(path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
