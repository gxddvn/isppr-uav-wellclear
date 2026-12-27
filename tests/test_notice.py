import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]
LICENSES = ROOT / "omyn" / "assets" / "licenses"
MADE_BY_BUILD = {"python.txt", "page.txt"}  # їх додає packaging/build.py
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


def test_license_texts_lie_next_to_their_index():
    index = (LICENSES / "README.txt").read_text(encoding="utf-8")
    named = set(re.findall(r"[\w.-]+\.txt", index)) - MADE_BY_BUILD
    assert named == {file.name for file in LICENSES.iterdir()} - {"README.txt"}


def test_licenses_tell_about_the_qt_we_use():
    """LGPL просить сказати, де взяти код саме цієї версії Qt."""
    index = (LICENSES / "README.txt").read_text(encoding="utf-8")
    libraries = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    qt = next(one.split("==")[1] for one in libraries if one.startswith("pyside6-webengine"))
    qt, chromium = qt.rsplit(".", 1)  # Qt WebEngine зветься за версією Chromium: 6.140.0
    assert index.count(f"Qt {qt}, Qt WebEngine 6.{chromium}.") == 2, "українською й англійською"
    for address in (f"/{qt}/", f"/qtwebengine/6.{chromium}/6.{chromium}.", f"/pyside6/PySide6-{qt}-src/"):
        assert index.count(address) == 2, address
