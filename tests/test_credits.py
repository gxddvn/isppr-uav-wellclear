"""Автори моделей і карти підписані в README, у NOTICE й у вікні «Про програму»."""

import re

import pytest

from app import texts
from core.paths import MODELS_3D_DIR, ROOT

PLACES = {
    "README": (ROOT / "README.md").read_text(encoding="utf-8"),
    "NOTICE": (ROOT / "NOTICE").read_text(encoding="utf-8"),
    "Про програму": texts.ABOUT,
}


@pytest.mark.parametrize("place", PLACES)
@pytest.mark.parametrize("folder", sorted(p.name for p in MODELS_3D_DIR.iterdir() if p.is_dir()))
def test_model_author_is_credited(place, folder):
    info = (MODELS_3D_DIR / folder / "license.txt").read_text(encoding="utf-8")
    source = re.search(r"\* source:\s*(\S+)", info).group(1)
    author = re.search(r"\* author:\s*(\S+)", info).group(1)
    license_url = re.search(r"\* license type:.*?creativecommons\.org(\S+?)\)", info).group(1)
    for part in (source, author, license_url):
        assert part in PLACES[place]


@pytest.mark.parametrize("place", PLACES)
def test_openstreetmap_is_credited(place):
    assert "OpenStreetMap contributors" in PLACES[place]
    assert "https://www.openstreetmap.org/copyright" in PLACES[place]
