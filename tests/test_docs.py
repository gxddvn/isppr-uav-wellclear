"""Пояснення логіки в docs/ не розходиться з кодом: ті самі числа й той самий приклад."""

import dataclasses
import re
import tomllib
from pathlib import Path

import numpy as np
import pytest

from omyn.core import config
from omyn.core.advisor.candidates import cost
from omyn.core.advisor.criteria import Criterion, judge
from omyn.core.advisor.futures import Futures
from omyn.core.encounter import encounters
from omyn.core.motion import Action, Maneuver
from omyn.core.risk import assess
from omyn.core.world import NO_DISTRICTS, Ground
from omyn.data.demos import HEAD_ON
from omyn.session import Session, Suggestions
from omyn.session.commands import Start

ROOT = Path(__file__).parents[1]
UKRAINIAN, ENGLISH = (ROOT / "docs" / name for name in ("logic.md", "logic.en.md"))
# Ці числа описують сцену й показ, а не рішення
OF_THE_SCENE = {
    *("FARTHEST", "HIGHEST", "HIGHEST_DISTRICT", "WIDEST", "MOST_AIRCRAFT", "MOST_OBSTACLES", "MOST_POINTS"),
    *("SLOWEST_ON_ROUTE", "SAME_PLACE", "ON_ROUTE", "STAYS", "NEW_ALTITUDE", "NEW_DRONE_ALTITUDE", "NEW_SIZE"),
    *("COPY_SHIFT", "RATES", "REMEMBERED_S", "LONGEST_ROUTE_S", "NEAR_ROUTE"),
}
EXAMPLE = [
    Maneuver(Action.KEEP),
    Maneuver(Action.RIGHT, 90),
    Maneuver(Action.LEFT, 60),
    Maneuver(Action.DESCEND, 60),
]


def rows(text: str) -> list[list[str]]:
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in text.splitlines() if line[:1] == "|"]


def numbers(text: str, page: Path) -> list[float]:
    """У списку з комами число й роздільник розрізняємо за пропуском: «0,5, 0,75»."""
    comma = page == UKRAINIAN
    return [float(one.replace(",", ".")) for one in re.findall(r"\d+(?:,\d+)?" if comma else r"\d+(?:\.\d+)?", text)]


@pytest.mark.parametrize("page", [UKRAINIAN, ENGLISH], ids=lambda page: page.name)
def test_every_number_of_a_decision_is_explained(page):
    told = {row[0].strip("`"): row for row in rows(page.read_text(encoding="utf-8")) if row[0].startswith("`")}
    names = {name for name in vars(config) if name.isupper()}
    assert names - told.keys() == OF_THE_SCENE
    assert told.keys() <= names
    for name, row in told.items():
        value = getattr(config, name)
        if dataclasses.is_dataclass(value):
            value = dataclasses.astuple(value)
        text = row[2] if isinstance(getattr(config, name), config.Limits) else row[1]
        assert numbers(text, page) == list(np.atleast_1d(value)), name


def test_both_languages_say_the_same():
    """Ті самі розділи, формули, таблиці й джерела."""

    def shape(page: Path) -> dict[str, list]:
        text = page.read_text(encoding="utf-8")
        formulas = re.findall(r"```math\n.+?\n```|\$[^$\n]+\$", text, re.S)
        return {
            "sections": [line.split()[0] for line in text.splitlines() if line.startswith("#")],
            "tables": [len(row) for row in rows(text)],
            "formulas": [re.sub(r"\\text\{[^}]*\}", "", one).replace("{,}", ".") for one in formulas],
            "links": re.findall(r"\]\((http[^)]+|\.\./[^)]+)\)", text),
        }

    assert shape(UKRAINIAN) == shape(ENGLISH)


@pytest.mark.parametrize("page", [UKRAINIAN, ENGLISH], ids=lambda page: page.name)
def test_links_lead_to_files(page):
    links = re.findall(r"\]\((?!http|#)([^)#]+)", page.read_text(encoding="utf-8"))
    assert links
    for link in links:
        assert (page.parent / link).exists(), link


@pytest.fixture(scope="module")
def decision():
    """Перша порада в сценарії «Лоб у лоб»."""
    session = Session(HEAD_ON)
    session.execute(Start())
    advised = None
    while advised is None:
        advised = next((one for one in session.advance() if isinstance(one, Suggestions) and one.suggestions), None)
    flight = session._now.flight
    [met] = encounters(flight, ())
    futures = Futures(flight, (), Ground(HEAD_ON, NO_DISTRICTS))
    return flight, met, futures.try_out("wing", EXAMPLE).payoff, advised.suggestions[0]


@pytest.mark.parametrize("page", [UKRAINIAN, ENGLISH], ids=lambda page: page.name)
def test_example_is_what_the_program_does(page, decision):
    flight, met, payoff, suggestion = decision
    text = page.read_text(encoding="utf-8")
    example = text[text.index("### ") : text.index("## ", text.index("### ") + 4)]

    risk = assess(met).value
    criterion, scores = judge(payoff, risk, config.SAFE_PAYOFF)
    scores = scores - np.array([cost(one, flight.states()[0]) for one in EXAMPLE]) * (1 - risk)
    assert criterion is Criterion.LAPLACE
    assert suggestion.options[0].maneuver == EXAMPLE[1]
    assert [row[1:] for row in rows(example)[2:]] == [
        [f"{value:.2f}".replace(".", "," if page == UKRAINIAN else ".") for value in (*line, score)]
        for line, score in zip(payoff, scores, strict=True)
    ]
    facts = [flight.time, met.violation_in, met.closest.horizontal, met.closest.vertical]
    told = [round(fact, 1) for fact in facts] + [round(met.zones, 2), round(risk, 2)]
    assert set(told) <= set(numbers(example, page))


@pytest.mark.parametrize("name", ["README.md", "README.en.md"])
def test_links_and_pictures_lead_to_real_files(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)#]+)[^)]*\)", text) + re.findall(r'src="([^"]+)"', text)
    local = [link for link in links if not link.startswith("http")]
    assert local
    assert [link for link in local if not (ROOT / link).exists()] == []


def test_release_of_this_version_has_notes():
    """Без них тег не створить чернетку релізу."""
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    notes = (ROOT / "docs" / "releases" / f"{version}.md").read_text(encoding="utf-8")
    assert {"Omyn-Mac.zip", "Omyn-Windows.zip"} <= set(re.findall(r"Omyn-\w+\.zip", notes))
    assert set(re.findall(r"wellclear/(?:blob/)?(v[\d.]+\d)/", notes)) == {f"v{version}"}
