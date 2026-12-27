import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
NAMES = {  # у NOTICE названо інакше
    "react-dom": "react",
    "pyside6-webengine": "pyside6",
    "@fontsource-variable/onest": "onest",
    "@fontsource/ibm-plex-mono": "ibm plex mono",
}


def test_everything_borrowed_is_in_notice():
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8").lower()
    page = json.loads((ROOT / "ui" / "package.json").read_text(encoding="utf-8"))["dependencies"]
    program = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    borrowed = [*page, *(re.split("[=<>]", one)[0] for one in program)]
    missing = [one for one in borrowed if NAMES.get(one, one) not in notice]
    assert not missing, f"немає в NOTICE: {missing}"
