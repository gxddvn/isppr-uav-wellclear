"""Файл сцени (JSON): ім'я, час створення, об'єкти, мінімальні висоти районів, швидкість програвання й хто маневрує."""

import json
import os
from datetime import datetime


def read_scenario(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_scenario(
    path: str, objects: list[dict], min_altitudes: dict[str, float], speed_factor: float, control: str
) -> None:
    scenario = {
        "name": os.path.basename(path),
        "created_at": datetime.now().isoformat(),
        "speed_factor": speed_factor,
        "control": control,
        "min_altitudes": min_altitudes,
        "objects": objects,
    }
    text = json.dumps(scenario, indent=4, ensure_ascii=False)  # спершу весь текст: помилка не зіпсує наявний файл
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
