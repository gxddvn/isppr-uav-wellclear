"""Шаблони симуляцій: файл JSON з іменем, часом створення, об'єктами сцени й мінімальними висотами районів."""

import json
import os
from datetime import datetime


def read_scenario(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_scenario(path: str, objects: list[dict], min_altitudes: dict[str, float]) -> None:
    scenario = {
        "name": os.path.basename(path),
        "created_at": datetime.now().isoformat(),
        "min_altitudes": min_altitudes,
        "objects": objects,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scenario, f, indent=4, ensure_ascii=False)
