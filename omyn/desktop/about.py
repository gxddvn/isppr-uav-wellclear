"""Що програма каже про себе: версія, тексти ліцензій і де її код."""

from importlib.metadata import version
from pathlib import Path

from omyn.contract import Outside

VERSION = version("omyn")
LICENSES = Path(__file__).parents[1] / "assets" / "licenses"
CODE = "https://github.com/gxddvn/isppr-uav-wellclear"


def address(what: Outside) -> str:
    """Що відкрити в системі, поза вікном програми. Адреси лежать тут, а не в сторінці: вона просить лише за назвою."""
    match what:
        case Outside.LICENSES:
            return LICENSES.as_uri()
        case Outside.CODE:
            return CODE
