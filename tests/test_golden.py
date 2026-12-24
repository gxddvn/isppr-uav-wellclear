"""Знімок поточної поведінки. Падіння тут означає: логіка змінилася. Навмисно чи ні — вирішує автор зміни."""

import pytest

from tests.golden import load_risk_cases, load_scenarios, observe, risk_of

SCENARIOS = load_scenarios()


def flat(value, path=""):
    """{"a": {"b": 1}} → {"a.b": 1}, щоб у звіті було видно, яке саме число змінилося."""
    if isinstance(value, dict):
        return {k: v for key, child in value.items() for k, v in flat(child, f"{path}.{key}").items()}
    return {path.lstrip("."): value}


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_behaves_as_recorded(name):
    expected, actual = flat(SCENARIOS[name]["now"]), flat(observe(SCENARIOS[name]))
    assert actual.keys() == expected.keys()
    changed = {
        k: (expected[k], actual[k])
        for k in expected
        if actual[k] != (pytest.approx(expected[k], abs=0.011) if isinstance(expected[k], float) else expected[k])
    }
    assert not changed, "було → стало"


@pytest.mark.parametrize("case", load_risk_cases(), ids=lambda case: case["title"])
def test_risk_is_as_recorded(case):
    assert risk_of(case) == pytest.approx(case["risk"], abs=2e-4)
