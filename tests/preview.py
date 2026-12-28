"""
Прев'ю для браузера у зібраному вигляді: політ, миша, клавіші. У фоні, на екрані нічого не з'являється:

    uv run python tests/preview.py                   п'ять сценаріїв обома мовами й темами
    uv run python tests/preview.py --photos тека     ще й записати знімки

Окремо від pytest: тут працює весь браузер. Час на сторінці йде швидше, ніж насправді, самі записи ті самі.
"""

import argparse
import functools
import http.server
import itertools
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from hands import IN_BACKGROUND, Hands
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from omyn.data.demos import Demo

ROOT = Path(__file__).parents[1]
SITE = ROOT / "site"
SIZE = (1280, 720)
FASTER = 20  # у стільки разів час на сторінці швидший
PLAY, AGAIN = ".flight button:nth-child(1)", ".flight button:nth-child(2)"
STATES = {"over": "flight_over", "start": "stopped", "paused": "paused", "flying": "flying"}
LANGUAGES, THEMES = ("uk", "en"), ("light", "blue")
LAND = "getComputedStyle(document.documentElement).getPropertyValue('--land')"
SPEED_UP = f"""{{
  const own = window.setInterval;
  window.setInterval = (step, every) => own(() => {{ for (let i = 0; i < {FASTER}; i++) step(); }}, every);
}}"""
KEPT = """
(async () => { window.kept = JSON.stringify([
  localStorage.length, sessionStorage.length, document.cookie.length,
  (await indexedDB.databases()).length, (await caches.keys()).length,
  (await navigator.serviceWorker.getRegistrations()).length]) })(); 0
"""
# Клавіші разом із Cmd чи Ctrl: чи не забрала їх сторінка собі
LISTEN = """
window.heard = [];
window.addEventListener("keydown", (key) => {
  if (key.key.length === 1) heard.push({ taken: key.defaultPrevented });
}); 0
"""
# Усе, що не має змінитися, хоч би що натискали
SEEN = "document.querySelector('.panels').innerText + document.querySelectorAll('.mark').length"


class Page(QWebEnginePage):
    """Сторінка, яка пам'ятає, на що скаржилася."""

    def __init__(self, profile: QWebEngineProfile, view: QWebEngineView) -> None:
        super().__init__(profile, view)
        self.errors: list[str] = []

    def javaScriptConsoleMessage(  # noqa: N802 — так цей метод назвав Qt
        self, level: QWebEnginePage.JavaScriptConsoleMessageLevel, message: str, line: int, source: str
    ) -> None:
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errors.append(f"{message} ({source}:{line})")


class Browser(Hands):
    def __init__(self, address: str, language: str) -> None:
        view = QWebEngineView()
        super().__init__(view)
        self.words = json.loads((ROOT / "ui" / "texts" / f"{language}.json").read_text(encoding="utf-8"))
        self.profile = QWebEngineProfile(view)  # без назви — отже, нічого не пише на диск
        self.profile.setHttpAcceptLanguage(language)
        faster = QWebEngineScript()
        faster.setSourceCode(SPEED_UP)
        faster.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        faster.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(faster)
        self.page = Page(self.profile, view)
        view.setPage(self.page)
        view.resize(*SIZE)
        view.show()
        view.load(QUrl(address))

    def says(self, state: str) -> bool:
        return self.words[STATES[state]] in str(self.js("document.querySelector('.time')?.textContent ?? ''"))

    def opened(self) -> None:
        self.wait("панелі", lambda: self.box(".profile"))
        self.wait("карту", lambda: self.box(".scene[data-city]"))
        assert self.says("start"), "сторінка має відкриватися на початку польоту"

    def choose(self, demo: Demo) -> None:
        self.press(".top-bar .popup button")
        self.press(f".menu button:nth-child({list(Demo).index(demo) + 1})")
        name = "document.querySelector('.popup-label').textContent"
        self.wait(f"сценарій {demo}", lambda: self.js(name) == self.words[f"demo_{demo}"], seconds=5)
        self.wait("його початок", lambda: self.says("start"), seconds=5)

    def photo(self, folder: Path | None, name: str) -> None:
        if folder:
            self.settle()
            assert self.view.grab().save(str(folder / f"{name}.png"))

    def close(self) -> None:
        self.view.close()
        self.page.deleteLater()  # раніше за профіль: інакше Qt скаржиться
        self.pause(0.1)
        assert not self.page.errors, self.page.errors


def fly(browser: Browser, demo: Demo, folder: Path | None, name: str) -> None:
    """Від старту до розходження: порада, відлік, маневр, повернення, кінець."""
    browser.choose(demo)
    assert browser.box(".numbers .number"), "немає даних апарата"
    browser.drag(".chart", SIZE[0] / 2, SIZE[1] / 2)  # перемотки немає, а потягнути профіль однаково спробують
    browser.press(PLAY)
    browser.wait("пораду з відліком", lambda: browser.box(".countdown"))
    browser.press(PLAY)
    browser.wait("паузу", lambda: browser.says("paused"), seconds=5)
    browser.photo(folder, f"{name}-advice")
    assert browser.box(".countdown"), "на паузі порада лишається на екрані"
    browser.settle()  # сцену малює процесор, і вона відстає від панелей на кадр
    before = browser.js(SEEN)
    browser.pause(0.5)
    now = browser.js(SEEN)
    assert now == before, f"на паузі щось змінилося: {before} → {now}"
    browser.press(PLAY)
    browser.wait("маневр", lambda: browser.box(".doing"))
    browser.photo(folder, f"{name}-maneuver")
    browser.wait("кінець польоту", lambda: browser.says("over"), seconds=60)
    assert browser.box(".top-bar .level.calm"), "наприкінці має бути спокійно"
    assert "0:00" not in str(browser.js("document.querySelector('.chart').textContent")), "профіль не йде за польотом"
    browser.photo(folder, f"{name}-end")


def meddle(browser: Browser) -> None:
    """Миша й клавіші, якими у програмі правлять сцену. Тут від них не має змінитися нічого."""
    browser.press(PLAY)
    browser.wait("пораду", lambda: browser.box(".countdown"))
    browser.press(PLAY)
    browser.wait("паузу", lambda: browser.says("paused"), seconds=5)
    fields = browser.js("document.querySelectorAll('input, select, textarea, [contenteditable]').length")
    assert fields == 0, "на сторінці є поле, яке можна змінити"

    drone = ".mark .label.drone"
    browser.press(".camera button:nth-child(2)")  # вибирає апарат і стежить за ним
    browser.wait("вибраний апарат", lambda: browser.box(".mark .selected"), seconds=5)
    browser.pause(1)  # камера долетіла
    browser.settle()
    before = browser.js(SEEN)
    keys = [Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_Return, "d", "z", "1"]
    browser.type(*keys)
    commands = [Qt.Key.Key_Z, Qt.Key.Key_Y, Qt.Key.Key_D, Qt.Key.Key_S, Qt.Key.Key_O, Qt.Key.Key_N]
    browser.js(LISTEN)
    browser.type(*commands, control=True)
    assert browser.js("heard.length") == len(commands), "клавіші не дійшли до сторінки"
    assert not browser.js("heard.filter((one) => one.taken).length"), "ці клавіші мають лишитися браузеру"
    browser.settle()
    assert browser.js(SEEN) == before, "клавіші щось змінили"
    mark = ".mark:has(.selected)"
    browser.drag(mark, SIZE[0] / 2, SIZE[1] / 4)  # апарат лишається, де був, а їде карта
    for line in (".choice", ".stay", ".event", ".chart"):
        browser.press(line)
    browser.settle()
    assert browser.js(SEEN) == before, "миша щось змінила"
    browser.type(Qt.Key.Key_Escape)
    browser.wait("нікого не вибрано", lambda: not browser.box(".mark .selected"), seconds=5)
    assert browser.box(drone)
    browser.type(Qt.Key.Key_Space)
    browser.wait("політ після пробілу", lambda: browser.says("flying") or browser.says("over"), seconds=5)
    browser.press(AGAIN)
    browser.wait("початок", lambda: browser.says("start"), seconds=5)


def look(browser: Browser) -> None:
    """Карту крутять і наближають, вигляд міняють перемикачем."""
    whole = ".camera button:first-child[aria-pressed=true]"
    browser.press(".camera button:first-child")
    browser.wait("усю сцену", lambda: browser.box(whole), seconds=5)
    browser.turn_wheel(SIZE[0] / 2, SIZE[1] / 3, steps=2)
    browser.wait("наближення колесом", lambda: not browser.box(whole), seconds=5)
    browser.press(".camera button:first-child")
    whose = "document.querySelector('.numbers .whose').textContent"
    drone = browser.js(whose)
    browser.press(".mark:has(.label:not(.drone, .thing, .alarm))")  # літак
    browser.wait("дані літака після кліку", lambda: browser.js(whose) != drone, seconds=5)


def repaint(browser: Browser) -> None:
    light = browser.js(LAND)
    browser.press(".tools button")
    browser.wait("«Креслення»", lambda: browser.js(LAND) != light, seconds=5)
    browser.wait("карту в новому вигляді", lambda: browser.box(".scene[data-city]"))


def reload(browser: Browser) -> None:
    """Після перезавантаження все як спочатку, у сховищах браузера порожньо."""
    land = browser.js(LAND)
    browser.js(KEPT)
    kept = json.loads(str(browser.wait("сховища", lambda: browser.js("window.kept"), seconds=5)))
    assert not any(kept), f"у браузері щось лишилося: {kept}"
    browser.view.reload()
    browser.wait("нову сторінку", lambda: not browser.js("window.kept"))
    browser.opened()
    assert browser.js(LAND) != land, "вигляд мав стати таким, як спочатку"


def run(language: str, theme: str, folder: Path | None) -> None:
    handler = functools.partial(Quiet, directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = Browser(f"http://127.0.0.1:{server.server_port}/site/preview.html", language)
        browser.opened()
        if theme == "light":
            meddle(browser)
            print(f"✓ {language}: ні мишею, ні клавішами нічого не змінити")
            look(browser)
            print(f"✓ {language}: карту наближають, клік на апарат показує його дані")
        else:
            repaint(browser)
        for demo in Demo:
            fly(browser, demo, folder, f"{demo}-{language}-{theme}")
            print(f"✓ {language}, {theme}: {demo} проходить від старту до розходження")
        if theme == "blue":
            reload(browser)
            print(f"✓ {language}: після перезавантаження все як спочатку, у браузері порожньо")
        browser.close()
        server.shutdown()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--photos", type=Path, help="у яку теку записати знімки")
    options.add_argument("--part", nargs=2, metavar=("МОВА", "ТЕМА"), help="лише один прохід, без нової збірки")
    chosen = options.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not chosen.part:
        npm = shutil.which("npm") or "npm"
        subprocess.run([npm, "run", "--silent", "build:site"], cwd=ROOT / "ui", check=True, capture_output=True)
        parts = itertools.product(LANGUAGES, THEMES)
        started = [subprocess.Popen([sys.executable, *sys.argv, "--part", *part]) for part in parts]
        return max(process.wait() for process in started)
    os.environ.update(IN_BACKGROUND)  # раніше за QApplication
    application = QApplication(sys.argv[:1])
    try:
        run(*chosen.part, chosen.photos)
    except AssertionError as error:
        print(f"✗ {', '.join(chosen.part)}: {error}")
        return 1
    finally:
        application.closeAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
