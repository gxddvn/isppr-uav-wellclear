"""
Один прохід усією програмою: сцена, старт, рух, клік по апарату й знімок.

    uv run python tests/window.py --photo window.png    у фоні, на екрані нічого не з'являється
    uv run python tests/window.py --show                у справжньому вікні, так GitHub перевіряє Windows
    uv run python tests/window.py --show --smooth       ще й вимагати 50 кадрів за секунду, потрібна відеокарта

Окремо від pytest: тут працює весь браузер.
"""

import argparse
import http.server
import json
import logging
import os
import signal
import sys
import tempfile
import threading
import time
import urllib.request
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import ClassVar

from openstreetmap import TOWN, found_text, map_text, service
from PySide6.QtCore import QEventLoop, QObject, QPoint, QPointF, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QDesktopServices, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWebEngineCore import QWebEngineScript
from PySide6.QtWidgets import QApplication

from omyn.contract.samples import two_drones
from omyn.core.world import Aircraft, Scenario, Waypoint
from omyn.data import KYIV
from omyn.data.cities import Cities
from omyn.data.demos import CROSSING, DEMOS, Demo
from omyn.data.project import read_project
from omyn.desktop import log
from omyn.desktop.desk import Desk
from omyn.desktop.main import create_application
from omyn.desktop.page import HOME
from omyn.desktop.page_build import build_if_needed
from omyn.desktop.window import Window
from omyn.session import Session, Suggestions, Update, commands

SIZE = (1024, 740)  # як на GitHub у Windows. Таке вікно майже квадратне, і сцену по боках видно найменше
BUSY_S = 0.3  # стільки програма рахує без перерви раз на секунду
MEASURE_S = 4
PLAY, BEST = ".profile button.main", ".choice.best"
# Рядки поради, які не вмістилися. Українською вони найдовші
CUT = """[...document.querySelectorAll(".options ul, .options ul *")]
    .filter((one) => one.scrollWidth > one.clientWidth + 1 && getComputedStyle(one).overflowX !== "visible")
    .map((one) => one.textContent).join("; ")"""
SMOOTH_FPS = 50
LONGEST_MS = 100  # довша пауза між кадрами — вже ривок

# Без вікна відеокарта недоступна, тож малює процесор. Без першого параметра сцена у фоні не створюється
IN_BACKGROUND = {
    "QT_QPA_PLATFORM": "offscreen",
    "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu-compositing --use-angle=swiftshader --enable-unsafe-swiftshader",
}

COUNT_FRAMES = """
window.gaps = []; (function count(last) {
  requestAnimationFrame((now) => { if (!gaps) return; if (last) gaps.push(now - last); count(now); });
})(0)
"""

# Скільки програм малювання створено за весь час і скільки буферів та картинок зараз у пам'яті відеокарти
COUNT_GRAPHICS = """
window.graphics = { programs: 0, kept: 0 }; (() => {
  const card = WebGL2RenderingContext.prototype;
  for (const [name, part, step] of [["createProgram", "programs", 1], ["createBuffer", "kept", 1],
    ["deleteBuffer", "kept", -1], ["createTexture", "kept", 1], ["deleteTexture", "kept", -1]]) {
    const own = card[name];
    card[name] = function (...rest) { graphics[part] += step; return own.apply(this, rest); };
  }
})(); 0
"""

NO_GRAPHICS = "HTMLCanvasElement.prototype.getContext = () => null"

ASK_SERVER = """
fetch("http://HOST/fetch", { mode: "no-cors" }).catch(() => 0);
new Image().src = "http://HOST/image";
document.head.append(Object.assign(document.createElement("script"), { src: "http://HOST/script" }));
navigator.sendBeacon("http://HOST/beacon", "");
new WebSocket("ws://HOST/socket");
0
"""


class BusySession(Session):
    """Сесія, яка на прохання раз на секунду важко рахує посеред кроку."""

    busy = False
    _rested = 0.0

    def advance(self) -> list[Update]:
        if self.busy and time.monotonic() - self._rested > 1:
            self._rested = time.monotonic()
            while time.monotonic() - self._rested < BUSY_S:
                pass
        return super().advance()


class Complaints(logging.Handler):
    """Запам'ятовує, на що скаржиться відеокарта: сцену видно й тоді, коли якась лінія не намалювалася."""

    def __init__(self) -> None:
        super().__init__()
        self.heard: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        if "WebGL: " in record.getMessage():
            self.heard.append(record.getMessage())


class Check:
    def __init__(self, session: BusySession, cities: Cities, folder: Path) -> None:
        self.complaints = Complaints()
        logging.getLogger("omyn.page").addHandler(self.complaints)
        self.session = session
        self.window = Window(Desk(self.session, cities, folder))
        self.window.resize(*SIZE)
        self.heard: list[dict] = []
        self.window.program.message.connect(lambda text: self.heard.append(json.loads(text)))
        self.window.show()

    def wait(self, what: str, ready: Callable[[], object], seconds: float = 30) -> object:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if result := ready():
                return result
            self.pause(0.02)
        raise AssertionError(f"не дочекалися: {what}")

    def told(self, kind: str, part: str) -> bool:
        """Чи є ці слова в останньому такому повідомленні програми."""
        said = [message for message in self.heard if message["type"] == kind]
        return bool(said) and part in json.dumps(said[-1], separators=(",", ":"))

    def close(self) -> None:
        self.window.leave()  # перевірку закінчено, про незбережене не питаємо
        self.pause(0.2)  # вікно прибирає сторінку вже після закриття
        problems = [message for message in self.heard if message["type"] == "problem"]
        assert not problems, problems
        logging.getLogger("omyn.page").removeHandler(self.complaints)
        assert not self.complaints.heard, f"відеокарта: {self.complaints.heard[0]}, разів: {len(self.complaints.heard)}"

    def frames(self) -> list[dict]:
        return [message for message in self.heard if message["type"] == "frame"]

    @staticmethod
    def pause(seconds: float) -> None:
        loop = QEventLoop()
        QTimer.singleShot(round(seconds * 1000), loop.quit)
        loop.exec()

    def js(self, code: str) -> object:
        """Виконати код на сторінці й дочекатися результату."""
        answers: list[object] = []
        self.window.page.runJavaScript(code, 0, answers.append)
        self.wait(f"відповідь сторінки на {code[:40]}", lambda: answers, seconds=10)
        return answers[0]

    def settle(self) -> None:
        """
        Дочекатися, доки сторінка намалює все, що вже почула. Без відеокарти це 10 кадрів за секунду: програма давно
        знає про новий апарат, а на екрані ще попередній. Людина такого не натисне, тож і перевірка не має.
        """
        self.js("window.drawn = 0; requestAnimationFrame(() => requestAnimationFrame(() => { drawn = 1 })); 0")
        self.wait("наступний кадр", lambda: self.js("drawn"), seconds=10)

    def click(self, x: float, y: float) -> None:
        QTest.mouseClick(self.window.view.focusProxy(), Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))

    def press(self, selector: str) -> None:
        """Натиснути мишею посередині кнопки."""
        self.click(*self.middle(selector))

    def middle(self, selector: str) -> tuple[float, float]:
        """Де воно, коли вже намалювалося й стало на місце. Апарат у польоті не спиняється: беремо, де він зараз."""
        box = self.wait(f"на екрані {selector}", lambda: self.box(selector), seconds=5)
        for _ in range(5):
            before = box
            self.settle()
            box = self.box(selector)
            if box == before:
                break
        assert box, f"зникло {selector}"
        return box["left"] + box["width"] / 2, box["top"] + box["height"] / 2

    def drag(self, selector: str, x: float, y: float) -> None:
        """Узяти мишею й перетягнути до точки вікна."""
        target, button = self.window.view.focusProxy(), Qt.MouseButton.LeftButton
        begin, steps = self.middle(selector), 5
        QTest.mousePress(target, button, pos=QPoint(*map(round, begin)))
        for step in range(1, steps + 1):
            at = [a + (b - a) * step / steps for a, b in zip(begin, (x, y), strict=True)]
            QTest.mouseMove(target, QPoint(*map(round, at)))
            self.pause(0.03)
        QTest.mouseRelease(target, button, pos=QPoint(round(x), round(y)))

    def type(self, *keys: Qt.Key | str, control: bool = False) -> None:
        """Натиснути клавіші. control — разом із Ctrl, на Mac це Cmd."""
        target = self.window.view.focusProxy()
        self.settle()
        for key in keys:
            if isinstance(key, str):
                QTest.keyClicks(target, key)
            else:
                held = Qt.KeyboardModifier.ControlModifier if control else Qt.KeyboardModifier.NoModifier
                QTest.keyClick(target, key, held)
        self.pause(0.05)

    def marks(self) -> int:
        return int(self.js("document.querySelectorAll('.mark').length"))

    def turn_wheel(self, x: float, y: float, steps: int) -> None:
        target = self.window.view.focusProxy()
        at, buttons, keys = QPointF(x, y), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
        phase, delta = Qt.ScrollPhase.NoScrollPhase, QPoint(0, 120 * steps)
        event = QWheelEvent(at, QPointF(target.mapToGlobal(at)), QPoint(), delta, buttons, keys, phase, False)
        QApplication.sendEvent(target, event)

    def box(self, selector: str) -> dict[str, float] | None:
        found = self.js(
            f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return ''; "
            "const { left, top, width, height } = e.getBoundingClientRect(); "
            "return JSON.stringify({ left, top, width, height }) })()"
        )
        return json.loads(str(found)) if found else None

    def reached_from_page(self) -> list[str]:
        """Пробує вийти зі сторінки в мережу всіма способами. Повертає адреси, які відповіли."""
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            host = f"127.0.0.1:{server.server_port}"
            with urllib.request.urlopen(f"http://{host}/python"):
                assert Server.reached == ["/python"], "сервер для перевірки не чує"
            self.js(ASK_SERVER.replace("HOST", host))
            self.pause(1)
            server.shutdown()
        return Server.reached[1:]

    def frame_gaps(self) -> list[float]:
        self.js(COUNT_FRAMES)
        self.pause(MEASURE_S)
        gaps = json.loads(str(self.js("(() => { const all = JSON.stringify(gaps); gaps = null; return all })()")))
        assert gaps, "сторінка не малює: мабуть, вікно сховане або його закрило інше"
        return gaps


class Server(http.server.BaseHTTPRequestHandler):
    """Замість інтернету: сервер на цьому ж комп'ютері, який запам'ятовує, хто до нього дійшов."""

    reached: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        self.reached.append(self.path)
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    do_POST = do_GET

    def log_message(self, format: str, *args: object) -> None:
        pass


def describe(gaps: list[float]) -> str:
    return f"{fps(gaps):.0f} кадрів за секунду, найдовша пауза {max(gaps):.0f} мс"


def fps(gaps: list[float]) -> float:
    return 1000 * len(gaps) / sum(gaps)


def run(photo: str | None, smooth: bool, folder: Path) -> None:
    cities = Cities(Path("немає"))  # лише те, що йде разом із програмою
    check = Check(BusySession(replace(two_drones(), city=KYIV)), cities, folder)
    check.wait("сцену з апаратами", lambda: check.box(".mark[data-id=a1]") and check.box(".profile"))
    print("✓ сцену показано")
    check.wait("карту міста", lambda: check.box(".scene[data-city]"))
    print("✓ карту міста завантажено")

    check.press(PLAY)
    check.wait("політ після «Старт»", lambda: check.frames()[-1]["time"] >= 1)
    first, last = (json.dumps(message["aircraft"]) for message in (check.frames()[-20], check.frames()[-1]))
    assert first != last, "апарати стоять на місці"
    print("✓ Python рухає апарати, сторінка отримує знімки")

    for aircraft in ("a1", "a2"):
        mark = check.box(f".mark[data-id={aircraft}]")  # стоїть просто на апараті
        assert mark
        check.click(mark["left"], mark["top"])
        chosen = f".mark[data-id={aircraft}] .selected"
        check.wait(f"вибраний {aircraft}", lambda selector=chosen: check.box(selector), seconds=5)
    print("✓ клік по апарату вибирає його")

    past = check.frames()[-1]["time"] / 2
    scale = check.box(".rewinder")
    assert scale
    share = past / float(str(check.js("document.querySelector('.rewinder').max")))
    check.click(scale["left"] + scale["width"] * share, scale["top"] + scale["height"] / 2)
    check.wait("перемотка", lambda: check.frames()[-1]["state"] == "paused", seconds=5)
    assert abs(check.frames()[-1]["time"] - past) < 1, "профіль перемотує не туди, куди натиснули"
    check.press(PLAY)
    check.wait("політ після перемотки", lambda: check.frames()[-1]["state"] == "flying", seconds=5)
    print("✓ профіль висоти перемотує політ")

    whole = ".camera button:first-child[aria-pressed=true]"
    assert check.box(whole), "камера спочатку показує всю сцену"
    check.turn_wheel(SIZE[0] / 2, SIZE[1] / 2, steps=2)
    check.wait("наближення колесом", lambda: not check.box(whole), seconds=5)
    check.press(".camera button:first-child")
    check.wait("знову всю сцену", lambda: check.box(whole), seconds=5)
    print("✓ камера слухається колеса й кнопки")

    restyle(check)
    repaint(check)
    refer(check)

    reached = check.reached_from_page()
    assert not reached, f"сторінка дісталася до {reached}"
    print("✓ сторінка не може вийти в інтернет")

    calm = check.frame_gaps()
    print(f"  Python вільний: {describe(calm)}")
    check.session.busy = True
    loaded = check.frame_gaps()
    check.session.busy = False
    print(f"  Python рахує по {BUSY_S} с: {describe(loaded)}")
    if smooth:
        for gaps in (calm, loaded):
            assert fps(gaps) >= SMOOTH_FPS and max(gaps) <= LONGEST_MS, "сцена завмирає"
        print("✓ сцена не завмирає")

    picture = check.window.view.grab()
    if photo:
        assert picture.save(photo), f"не записано {photo}"
        print(f"  знімок: {photo}")
    image = picture.toImage()
    left_half = range(0, image.width() // 2, 3)
    colors = {image.pixel(x, y) for x in left_half for y in range(0, image.height(), 3)}
    assert len(colors) >= 10, f"на знімку немає сцени, кольорів лише {len(colors)}"
    print("✓ сцену видно на знімку")

    check.close()
    build(cities, folder)
    lay(cities, folder)
    travel(cities, folder)
    show(cities, folder)
    decide(cities, folder)
    explain(cities, folder)


def restyle(check: Check) -> None:
    """Інша тема й інша мова посеред польоту: сцена створюється заново, а політ і камера лишаються."""
    before = check.frames()[-1]["time"]
    background = "getComputedStyle(document.querySelector('.card')).backgroundColor"
    light = check.js(background)
    check.press(".tools button[aria-expanded]")
    check.press(".settings input[name=theme]:not(:checked)")
    check.wait("синю тему", lambda: check.js(background) != light, seconds=5)
    check.wait("карту в новій темі", lambda: check.box(".scene[data-city]"), seconds=5)
    language = check.js("document.documentElement.lang")
    check.press(".settings input[name=language]:not(:checked)")
    check.wait("іншу мову", lambda: check.js("document.documentElement.lang") != language, seconds=5)
    check.wait("карту іншою мовою", lambda: check.box(".scene[data-city]"), seconds=5)
    check.press(".tools button[aria-expanded]")
    check.wait("апарати після зміни", lambda: check.box(".mark[data-id=a1]"), seconds=5)
    assert check.frames()[-1]["state"] == "flying" and check.frames()[-1]["time"] > before, "політ не пережив зміни"
    print("✓ тему й мову міняють посеред польоту")


def repaint(check: Check) -> None:
    """Тему міняють туди й назад: пам'ять відеокарти та сама. На Mac драйвер видаленого не звільняє, і вона б росла."""

    def in_memory() -> object:
        return check.js("JSON.stringify(graphics)")

    def there_and_back() -> None:
        for _ in range(2):
            check.press(".settings input[name=theme]:not(:checked)")
            check.wait("карту в іншій темі", lambda: check.box(".scene[data-city]"), seconds=5)

    def settled() -> object:
        """Назви на карті й малюнки для списку з'являються трохи згодом, на повільному комп'ютері ще пізніше."""
        seen = None
        while (now := in_memory()) != seen:
            seen = now
            check.pause(1.5)
        return seen

    check.press(PLAY)  # на паузі: у польоті лінії й підписи з'являються та зникають самі
    check.wait("паузу", lambda: check.frames()[-1]["state"] == "paused", seconds=5)
    check.press(".tools button[aria-expanded]")
    check.js(COUNT_GRAPHICS)
    there_and_back()
    before = settled()
    there_and_back()
    check.wait(f"ту саму пам'ять відеокарти: {before}", lambda: in_memory() == before, seconds=10)
    check.press(".tools button[aria-expanded]")
    check.press(PLAY)
    check.wait("політ після паузи", lambda: check.frames()[-1]["state"] == "flying", seconds=5)
    print("✓ від зміни теми пам'ять відеокарти не росте")


class Outside(QObject):
    """Замість системи отримує адреси, які програма хоче відкрити: ні Finder, ні браузер не з'являться."""

    def __init__(self) -> None:
        super().__init__()
        self.opened: list[QUrl] = []
        for scheme in ("file", "https"):
            QDesktopServices.setUrlHandler(scheme, self, "hear")

    @Slot(QUrl)
    def hear(self, address: QUrl) -> None:
        self.opened.append(address)

    def close(self) -> None:
        for scheme in ("file", "https"):
            QDesktopServices.unsetUrlHandler(scheme)


def refer(check: Check) -> None:
    """Код і тексти ліцензій відкриваються поза вікном програми."""
    outside = Outside()
    check.press(".tools button[aria-expanded]")
    check.press(".about button:first-of-type")
    check.press(".about button:last-of-type")
    check.wait("дві адреси", lambda: len(outside.opened) == 2, seconds=5)
    check.press(".tools button[aria-expanded]")
    outside.close()
    code, licenses = outside.opened
    assert code.host() == "github.com", code
    assert Path(licenses.toLocalFile(), "LGPL-3.0.txt").is_file(), licenses
    print("✓ код і тексти ліцензій відкриваються поза вікном")


def build(cities: Cities, folder: Path) -> None:
    """Редактор: сцена з нуля мишею, точне число, клавіші, збереження й закриття."""
    session = BusySession(Scenario(city=KYIV))
    check = Check(session, cities, folder)
    check.wait("список моделей", lambda: check.box(".model img"))
    left, top = SIZE[0] * 0.4, SIZE[1] * 0.45

    def aircraft() -> tuple[Aircraft, ...]:
        return session.scenario.aircraft

    check.drag(".model[data-kind=quadcopter]", left, top)
    check.wait("квадрокоптер на сцені", lambda: len(aircraft()) == 1, seconds=5)
    check.drag(".model[data-kind=plane]", left + 150, top - 60)
    check.wait("літак на сцені", lambda: len(aircraft()) == 2, seconds=5)
    speed = "document.querySelector('input[name=speed]')?.value"
    check.wait("поля літака", lambda: check.js(speed) == f"{aircraft()[1].speed * 3.6:.0f}", seconds=5)
    check.drag(".mark.course", left, top)
    check.wait("новий курс", lambda: 180 < aircraft()[1].start.course < 360, seconds=5)
    place = aircraft()[1].start
    check.drag(".mark[data-id=a2]", left + 180, top - 20)
    check.wait("нове місце", lambda: aircraft()[1].start.x > place.x, seconds=5)
    assert aircraft()[1].start.altitude == place.altitude, "апарат пересунули, а змінилася висота"
    print("✓ моделі тягнуть зі списку на карту, повертають і пересувають")

    check.press("input[name=speed]")
    check.type("180", Qt.Key.Key_Return)
    check.wait("швидкість 180 км/год", lambda: aircraft()[1].speed == 50, seconds=5)
    check.type(Qt.Key.Key_Space, Qt.Key.Key_Delete)  # фокус іще в полі: це не старт і не видалення
    check.type("1900", Qt.Key.Key_Return)
    check.wait("пояснення біля поля", lambda: check.box(".number-field [role=alert]"), seconds=5)
    assert len(aircraft()) == 2 and aircraft()[1].speed == 50 and check.frames()[-1]["state"] == "stopped"
    check.press(".mark[data-id=a1]")  # недописане лишається з літаком, а не переходить до сусіда
    check.wait("поля квадрокоптера", lambda: check.js(speed) == "54")
    assert not check.box(".number-field [role=alert]") and aircraft()[1].speed == 50
    print("✓ точне число вписують, а неможливе пояснюють")

    check.type(Qt.Key.Key_Delete)
    check.wait("видалений апарат", lambda: len(aircraft()) == 1, seconds=5)
    check.type(Qt.Key.Key_Z, control=True)
    check.wait("повернений апарат", lambda: len(aircraft()) == 2, seconds=5)
    check.press(".mark[data-id=a1]")
    check.press(".actions button")
    check.wait("копію", lambda: len(aircraft()) == 3, seconds=5)
    check.type(Qt.Key.Key_Space)  # це «Старт», хоч востаннє й натиснули кнопку «Копіювати»
    check.wait("політ", lambda: check.frames()[-1]["state"] == "flying", seconds=5)
    check.type(Qt.Key.Key_Space)
    check.wait("паузу", lambda: check.frames()[-1]["state"] == "paused", seconds=5)
    assert len(aircraft()) == 3, "пробіл натиснув кнопку"
    print("✓ клавіші видаляють, скасовують, починають і спиняють політ")

    heard = len(check.heard)
    os.kill(check.window.page.renderProcessPid(), signal.SIGTERM)
    check.wait("сторінку після падіння", lambda: any(one["type"] == "hello" for one in check.heard[heard:]))
    check.wait("сцену після падіння", lambda: check.box(".mark[data-id=a1]"))
    assert len(aircraft()) == 3 and check.frames()[-1]["state"] == "paused"
    print("✓ сторінка, яка впала, відкривається знову, а сцена лишається")

    file = folder / "Перша сцена.omyn"
    choices: list[Path | None] = [None, None, file]  # замість системного вікна: спершу передумали
    check.window.choose_file = lambda need, chosen: chosen(choices.pop(0))
    check.press(".top-bar .segments input:not(:checked)")
    check.wait("редактор", lambda: check.box(".model img"))
    check.press(".mark[data-id=a2]")
    check.wait("поле швидкості", lambda: check.box("input[name=speed]"), seconds=5)
    check.press("input[name=speed]")
    check.type("216")
    check.type(Qt.Key.Key_S, control=True)
    check.wait("збереження з поля", lambda: len(choices) == 2, seconds=5)
    assert aircraft()[1].speed == 60, "зберігають без щойно вписаного числа"
    print("✓ зберігають просто з поля, разом із вписаним числом")
    check.window.close()
    check.wait("питання про незбережене", lambda: check.box("dialog.unsaved"), seconds=5)
    check.press("dialog.unsaved button.main")
    check.wait("закрите питання", lambda: not check.box("dialog.unsaved") and len(choices) == 1, seconds=5)
    check.pause(0.3)
    assert check.window.isVisible(), "людина передумала зберігати, а програма закрилася"
    check.window.close()
    check.wait("питання вдруге", lambda: check.box("dialog.unsaved"), seconds=5)
    check.press("dialog.unsaved button.main")
    check.wait("закрите вікно", lambda: not check.window.isVisible(), seconds=5)
    assert read_project(file, ()).scenario == session.scenario, "у файлі не та сцена"
    print("✓ незбережену сцену без питання не закрити")
    check.close()


def lay(cities: Cities, folder: Path) -> None:
    """Маршрут: п'ять точок клацають на карті, потім міняють висоту на профілі, вставляють і прибирають точку."""
    session = BusySession(Scenario(city=KYIV))
    check = Check(session, cities, folder)
    check.wait("список моделей", lambda: check.box(".model img"))
    width, height = SIZE

    def route() -> tuple[Waypoint, ...]:
        return session.scenario.aircraft[0].route if session.scenario.aircraft else ()

    check.drag(".model[data-kind=wing]", width * 0.35, height * 0.6)
    check.wait("дрон-крило", lambda: check.box(".add-point"), seconds=5)
    check.press(".add-point")
    for x, y in ((0.45, 0.4), (0.55, 0.6), (0.6, 0.3), (0.45, 0.25), (0.35, 0.35)):
        check.click(width * x, height * y)  # швидко, не чекаючи, доки програма відповість на попередній клік
    check.wait("п'ять точок", lambda: len(route()) == 5, seconds=5)
    check.type(Qt.Key.Key_Escape)
    check.wait("довжину маршруту", lambda: check.told("routes", '"length":'), seconds=5)
    print("✓ маршрут із п'яти точок клацають на карті")

    left, top = check.middle(".heights [data-point='3']")
    check.drag(".heights [data-point='3']", left, top - 40)
    check.wait("вищу точку", lambda: route()[2].altitude > route()[1].altitude, seconds=5)
    check.drag(".mark[data-id$=' between 2']", width * 0.48, height * 0.55)
    check.wait("вставлену точку", lambda: len(route()) == 6, seconds=5)
    check.type(Qt.Key.Key_Delete)
    check.wait("маршрут без вставленої точки", lambda: len(route()) == 5, seconds=5)
    assert len(session.scenario.aircraft) == 1, "разом із точкою зник апарат"
    print("✓ точки піднімають на профілі, вставляють і прибирають")
    check.close()


def travel(cities: Cities, folder: Path) -> None:
    """Інше місто: пошук, скасоване завантаження, завантажена карта й порожня сцена на ній. Інтернет тут несправжній."""
    own = folder / "інша тека"
    own.mkdir()
    with service() as server:
        server.body = map_text(TOWN)
        server.found = found_text(("Містечко", "Львівська область"), ("Містечко", "Сумська область"))
        addresses = {"services": {"search": server.address, "map": server.address}}
        (own / "settings.json").write_text(json.dumps(addresses), encoding="utf-8")
        session = BusySession(replace(CROSSING, city=KYIV))
        check = Check(session, Cities(own / "cities"), own)
        check.wait("сцену", lambda: check.box(".profile"))
        row = ".places button:not([disabled])"

        check.press(".top-bar .popup:nth-of-type(2) button")
        check.type("mist", Qt.Key.Key_Space)
        check.wait("знайдені місця", lambda: check.js(f"document.querySelectorAll('{row}').length") == 2, seconds=5)
        server.hold.clear()
        check.press(row)
        check.wait("хід завантаження", lambda: check.box(".download progress"), seconds=5)
        check.press(".download button")
        check.wait("скасоване завантаження", lambda: not check.box(".download"), seconds=5)
        server.hold.set()
        assert session.scenario.city == KYIV, "завантаження скасовано, а місто інше"
        check.press(row)
        check.wait("інше місто", lambda: session.scenario.city and session.scenario.city.id == "relation/7", seconds=10)
        assert not session.scenario.aircraft, "у новому місті апарати зі старого"
        check.wait("карту міста", lambda: check.js("document.querySelector('.scene').dataset.city") == "relation/7")
        check.close()
    print("✓ інше місто знаходять, завантажують і відкривають")


def show(cities: Cities, folder: Path) -> None:
    """Кожен готовий сценарій відкривається з меню одним кліком, а «Обгін» доходить до поради."""
    session = BusySession(Scenario(city=KYIV))
    check = Check(session, cities, folder)
    check.wait("порожню сцену", lambda: check.box(".profile"))
    for demo in (*Demo, Demo.OVERTAKING):
        check.press(".top-bar .popup button")
        check.press(f".menu .menu-title ~ button:nth-of-type({5 + [*Demo].index(demo)})")  # перші чотири — про файл
        check.wait(f"сценарій {demo}", lambda: session.scenario == DEMOS[demo], seconds=5)  # noqa: B023
        check.wait("апарати", lambda: check.marks() >= len(session.scenario.aircraft), seconds=5)
    check.press(PLAY)
    check.wait("пораду", lambda: check.box(BEST), seconds=20)
    check.close()
    print("✓ усі готові сценарії відкриваються з меню")


def decide(cities: Cities, folder: Path) -> None:
    """Загроза: режим вибирають мишею, пораду приймають одним кліком, а політ тим часом триває."""
    session = BusySession(replace(CROSSING, city=KYIV))
    session.execute(commands.Start())
    while not any(isinstance(news, Suggestions) and news.suggestions for news in session.advance()):
        pass
    session.execute(commands.Pause())
    check = Check(session, cities, folder)
    check.wait("пораду", lambda: check.box(BEST))
    assert not (cut := check.js(CUT)), f"у списку маневрів обрізано: {cut}"
    check.press(PLAY)
    check.wait("політ", lambda: check.frames()[-1]["state"] == "flying", seconds=5)
    check.press(".decision .segments label:last-child")
    check.wait("режим «маневрує сама» з відліком", lambda: check.box(".countdown"), seconds=5)
    check.press(".decision .segments label:first-child")
    check.wait("режим «лише радить»", lambda: not check.box(".countdown"), seconds=5)
    print("✓ режим вибирають мишею")
    check.press(BEST)
    check.wait("маневр після кліку", lambda: check.told("events", '"by":"operator"'), seconds=5)
    decided = check.frames()[-1]["time"]
    check.wait("політ після маневру", lambda: check.frames()[-1]["time"] > decided + 0.5, seconds=5)
    assert all(frame["state"] == "flying" for frame in check.frames()[-10:]), "політ зупинився сам"
    print("✓ пораду приймають одним кліком, політ не зупиняється")
    check.close()


def explain(cities: Cities, folder: Path) -> None:
    """Комп'ютер без 3D-графіки: сцени немає, але програма каже чому, а не мовчить порожнім вікном."""
    check = Check(BusySession(replace(two_drones(), city=KYIV)), cities, folder)
    script = QWebEngineScript()
    script.setSourceCode(NO_GRAPHICS)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    check.window.page.scripts().insert(script)
    check.window.view.load(HOME)
    check.wait("пояснення, чому немає сцени", lambda: check.box(".message.problem"))
    check.press(PLAY)
    check.wait("політ без сцени", lambda: check.frames()[-1]["time"] > 0, seconds=5)
    assert check.box(".message.problem"), "пояснення зникло, а сцени так і немає"
    check.close()
    print("✓ без 3D-графіки програма пояснює, чого бракує")


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--photo", help="куди записати знімок вікна")
    options.add_argument("--show", action="store_true", help="відкрити справжнє вікно, а не працювати у фоні")
    options.add_argument("--smooth", action="store_true", help="вимагати плавності, лише разом із --show")
    chosen = options.parse_args()
    if chosen.smooth and not chosen.show:
        options.error("у фоні малює процесор, плавність видно лише у справжньому вікні: додай --show")
    if not chosen.show:
        os.environ.update(IN_BACKGROUND)  # раніше за QApplication
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    log.configure()
    build_if_needed()
    application = create_application()
    try:
        with tempfile.TemporaryDirectory() as folder:  # налаштування людини не чіпаємо
            run(chosen.photo, chosen.smooth, Path(folder))
    except AssertionError as error:
        print(f"✗ {error}")
        return 1
    finally:
        application.closeAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
