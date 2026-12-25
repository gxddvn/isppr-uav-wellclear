"""README обіцяє лише те, що є: команди, файли й числа в ньому справжні, в обох мовах однакові."""

import re

import pytest

from core import config
from core.kyiv_map import KyivMap
from core.paths import MAPS_DIR, ROOT, TEMPLATES_DIR

README = (ROOT / "README.md").read_text(encoding="utf-8")
UKRAINIAN, ENGLISH = README.split("# In English")
LANGUAGES = pytest.mark.parametrize("text", [UKRAINIAN, ENGLISH], ids=["українська", "англійська"])


@LANGUAGES
def test_every_command_exists(text):
    commands = re.findall(r"python -m ([\w.]+)", text)
    assert {"app.main", "ml.train_model", "ml.evaluation", "core.map_generator"} <= set(commands)
    for module in set(commands) - {"venv"}:
        code = (ROOT / f"{module.replace('.', '/')}.py").read_text(encoding="utf-8")
        assert '__name__ == "__main__"' in code
    for requirements in re.findall(r"install -r (\S+)", text):
        assert (ROOT / requirements).is_file()


def test_every_link_leads_to_a_file():
    links = [link for link in re.findall(r"\]\(([^)]+)\)", README) if not link.startswith(("http", "#"))]
    assert "docs/window.png" in links
    assert [link for link in links if not (ROOT / link).exists()] == []


def test_both_languages_give_the_same_commands():
    def commands(text):
        blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
        return [re.sub(r"\s*#.*", "", block) for block in blocks]

    assert commands(UKRAINIAN) == commands(ENGLISH)


def test_numbers_are_the_ones_the_program_uses():
    kyiv_map = KyivMap()
    kyiv_map.load(MAPS_DIR / "kyiv_map_bounds.json", MAPS_DIR / "kyiv_districts_clean.geojson")
    assert f"{len(kyiv_map.districts)} районів" in UKRAINIAN
    assert f"{len(kyiv_map.districts)} districts" in ENGLISH
    assert f"на {config.FORECAST_S:.0f} секунд уперед" in UKRAINIAN
    assert f"looks {config.FORECAST_S:.0f} seconds ahead" in ENGLISH
    assert f"мовчить {config.ANSWER_S:.0f} секунди (у червоній зоні — {config.ANSWER_IN_DANGER_S:.0f})" in UKRAINIAN
    assert f"for {config.ANSWER_S:.0f} seconds ({config.ANSWER_IN_DANGER_S:.0f} second in the red zone)" in ENGLISH
    assert f"запасу {config.MIN_ALTITUDE_MARGIN:.0f} м" in UKRAINIAN
    assert f"plus a {config.MIN_ALTITUDE_MARGIN:.0f} m margin" in ENGLISH
    assert list(TEMPLATES_DIR.glob("*.json"))


def test_network_is_off_as_promised():
    assert not config.NETWORK_ENABLED
    assert "Її **вимкнено**, бо вона не краща за просте правило" in UKRAINIAN
    assert "It is **off** because it is no better than a simple rule" in ENGLISH
