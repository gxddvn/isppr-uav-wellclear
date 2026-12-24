"""
Золоті сценарії: як програма поводиться зараз.

Числа в scenarios/*.json і risk_cases.json — це знімок, а не еталон. Після навмисної зміни логіки перезаписати
й переглянути різницю в git:

    python -m tests.golden
"""

import json
from pathlib import Path

from core.flight import Control
from tests.world import MANEUVERS, World, plane, template, uav

SCENARIOS_DIR = Path(__file__).parent / "scenarios"
RISK_CASES_PATH = Path(__file__).parent / "risk_cases.json"


def load_scenarios():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(SCENARIOS_DIR.glob("*.json"))}


def load_risk_cases():
    return json.loads(RISK_CASES_PATH.read_text(encoding="utf-8"))


def world(objects, **options):
    """Сцена з тими самими налаштуваннями, що й у програмі: без нейромережі."""
    return World(objects, ml_risk=None, **options)


def risk_of(case):
    return round(world([uav(**case["uav"]), plane(**case["plane"])]).risk(), 4)


def objects_of(scenario):
    return template(scenario["template"]) if "template" in scenario else scenario["objects"]


def observe(scenario):
    """Усе, що знімок пам'ятає про сценарій: ризик, порада, вибір програми й політ із кожною відповіддю оператора."""
    objects = objects_of(scenario)
    options = world(objects).warning_options()
    danger = world(objects).danger_decision()
    return {
        "risk": round(world(objects).risk(), 4),
        "warning": {n: {"risk": round(o["risk"], 3), "altitude": round(o["altitude"], 2)} for n, o in options.items()},
        "danger": {"choice": danger["choice"], "scores": danger["scores"]},
        "flights": {name: world(objects).fly(operator=name) for name in MANEUVERS},
        "silent operator": {
            "програма лише радить": world(objects).fly(operator=None),
            "програма маневрує сама": world(objects, control=Control.ACT).fly(operator=None),
        },
    }


def record():
    for name, scenario in load_scenarios().items():
        scenario["now"] = observe(scenario)
        path = SCENARIOS_DIR / f"{name}.json"
        path.write_text(json.dumps(scenario, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"записано {path.name}")

    cases = [{**case, "risk": risk_of(case)} for case in load_risk_cases()]
    lines = ",\n".join("  " + json.dumps(case, ensure_ascii=False) for case in cases)
    RISK_CASES_PATH.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"записано {RISK_CASES_PATH.name}")


if __name__ == "__main__":
    record()
