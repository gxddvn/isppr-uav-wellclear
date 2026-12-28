"""Руки перевірки: миша, клавіші й погляд на сторінку, відкриту у вікні Qt. Спільне для window.py і preview.py."""

import json
import time
from collections.abc import Callable

from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

# Без вікна відеокарта недоступна, тож малює процесор. Без першого параметра сцена у фоні не створюється
IN_BACKGROUND = {
    "QT_QPA_PLATFORM": "offscreen",
    "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu-compositing --use-angle=swiftshader --enable-unsafe-swiftshader",
}


class Hands:
    def __init__(self, view: QWebEngineView) -> None:
        self.view = view

    def wait(self, what: str, ready: Callable[[], object], seconds: float = 30) -> object:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if result := ready():
                return result
            self.pause(0.02)
        raise AssertionError(f"не дочекалися: {what}")

    @staticmethod
    def pause(seconds: float) -> None:
        loop = QEventLoop()
        QTimer.singleShot(round(seconds * 1000), loop.quit)
        loop.exec()

    def js(self, code: str) -> object:
        """Виконати код на сторінці й дочекатися результату."""
        answers: list[object] = []
        self.view.page().runJavaScript(code, 0, answers.append)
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
        QTest.mouseClick(self.view.focusProxy(), Qt.MouseButton.LeftButton, pos=QPoint(round(x), round(y)))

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
        target, button = self.view.focusProxy(), Qt.MouseButton.LeftButton
        begin, steps = self.middle(selector), 5
        QTest.mousePress(target, button, pos=QPoint(*map(round, begin)))
        for step in range(1, steps + 1):
            at = [a + (b - a) * step / steps for a, b in zip(begin, (x, y), strict=True)]
            QTest.mouseMove(target, QPoint(*map(round, at)))
            self.pause(0.03)
        QTest.mouseRelease(target, button, pos=QPoint(round(x), round(y)))

    def type(self, *keys: Qt.Key | str, control: bool = False) -> None:
        """Натиснути клавіші. control — разом із Ctrl, на Mac це Cmd."""
        target = self.view.focusProxy()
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
        target = self.view.focusProxy()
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
