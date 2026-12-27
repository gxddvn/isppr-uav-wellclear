"""
Перевіряє програму ззовні, як людина: запускає її окремим процесом, клацає мишею, закриває й відкриває знову.

    uv run python tests/built.py dist/Omyn-Mac.zip --background     архів, який завантажить людина
    uv run python tests/built.py .venv/bin/omyn --background        програма з коду

З --background на екрані нічого не з'являється. Так GitHub перевіряє зібрані файли. Нічого для перевірки в саму
програму не вкладено: дивимося й клацаємо через порт налагодження, який є в кожному вікні Qt WebEngine і без змінної
середовища не відкривається.
"""

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from socket import socket

from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtWebSockets import QWebSocket

from omyn.desktop.about import VERSION

IN_BACKGROUND = {
    "QT_QPA_PLATFORM": "offscreen",
    "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu-compositing --use-angle=swiftshader",
}
START_S = 90  # перший запуск повільний: систему цікавить кожен новий файл
SETTINGS = ".tools button[aria-expanded]"
BEST = ".choice.best"
PLAY = ".profile button.main"


class Program:
    """Запущена програма, на яку дивимося через її сторінку."""

    def __init__(self, command: list[str], home: Path) -> None:
        with socket() as free:
            free.bind(("127.0.0.1", 0))
            self._port = free.getsockname()[1]
        # Своя тека програми: налаштувань людини не чіпаємо. У Windows її так не перенести, але там це машина GitHub
        own = {"QTWEBENGINE_REMOTE_DEBUGGING": f"127.0.0.1:{self._port}", "CFFIXED_USER_HOME": str(home)}
        self.log = home / "output.txt"
        with self.log.open("ab") as output:
            self.process = subprocess.Popen(command, env=os.environ | own, stdout=output, stderr=output, cwd=home)
        self._answers: dict[int, dict] = {}
        self._asked = 0
        self._socket = QWebSocket()
        self._socket.setMaxAllowedIncomingMessageSize(1 << 28)  # знімок вікна великий
        self._socket.setMaxAllowedIncomingFrameSize(1 << 28)
        self._socket.textMessageReceived.connect(self._hear)
        try:
            self._socket.open(QUrl(self.wait("сторінку програми", self._address, START_S)))
            self.wait("зв'язок зі сторінкою", self._socket.isValid)
        except AssertionError:
            self.close()
            raise

    def _address(self) -> str | None:
        assert self.process.poll() is None, f"програма закрилася, код {self.process.returncode}"
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self._port}/json/list", timeout=2) as answer:
                pages = json.load(answer)
        except OSError:
            return None
        return next((one["webSocketDebuggerUrl"] for one in pages if one["url"].startswith("omyn:")), None)

    def _hear(self, text: str) -> None:
        message = json.loads(text)
        if "id" in message:
            self._answers[message["id"]] = message

    def _ask(self, method: str, **params: object) -> dict:
        self._asked += 1
        number = self._asked
        self._socket.sendTextMessage(json.dumps({"id": number, "method": method, "params": params}))
        self.wait(f"відповідь на {method}", lambda: number in self._answers)
        answer = self._answers.pop(number)
        assert "error" not in answer, answer
        return answer["result"]

    def wait(self, what: str, ready: Callable[[], object], seconds: float = 30) -> object:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            QCoreApplication.processEvents()
            if result := ready():
                return result
            time.sleep(0.02)
        raise AssertionError(f"не дочекалися: {what}")

    def js(self, code: str) -> object:
        return self._ask("Runtime.evaluate", expression=code, returnByValue=True)["result"].get("value")

    def box(self, selector: str) -> list[float] | None:
        return self.js(
            f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return null; "
            "const { left, top, width, height } = e.getBoundingClientRect(); return [left, top, width, height] })()"
        )

    def press(self, selector: str) -> None:
        """Натиснути мишею посередині, коли воно вже стоїть на місці."""
        before = None
        while (box := self.wait(f"на екрані {selector}", lambda: self.box(selector))) != before:
            before = box
            time.sleep(0.1)
        left, top, width, height = box
        for type in ("mousePressed", "mouseReleased"):
            at = {"x": left + width / 2, "y": top + height / 2}
            self._ask("Input.dispatchMouseEvent", type=type, button="left", clickCount=1, **at)

    def text(self, selector: str) -> str:
        return str(self.js(f"document.querySelector({json.dumps(selector)})?.textContent ?? ''"))

    def photo(self, path: str) -> None:
        Path(path).write_bytes(base64.b64decode(self._ask("Page.captureScreenshot", format="png")["data"]))

    def close(self) -> None:
        self._socket.close()
        self.process.terminate()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()


def run(command: list[str], photo: str | None, home: Path) -> None:
    begin = time.monotonic()
    program = Program(command, home)
    try:
        program.wait("карту й апарати", lambda: program.box(".scene[data-city]") and program.box(".mark[data-id]"))
        print(f"✓ програма відкрилася з картою й апаратами, {time.monotonic() - begin:.0f} с")
        program.press(PLAY)
        program.wait("пораду", lambda: program.box(BEST), seconds=60)
        if photo:
            program.photo(photo)
        time.sleep(1)  # щойно показану пораду програма пів секунди не дає прийняти: клік міг призначатися попередній
        program.press(BEST)
        program.wait("кінець загрози", lambda: not program.box(BEST))
        print("✓ політ іде, порада з'являється, маневр виконується")
        program.press(SETTINGS)
        shown = program.text(".about .number")
        assert shown == VERSION, f"версія {shown}, а мала бути {VERSION}"
        chosen = program.js("document.querySelector('.settings input[name=theme]:not(:checked)').value")
        program.press(".settings input[name=theme]:not(:checked)")
        program.wait("іншу тему", lambda: program.js(checked("theme")) == chosen)
        time.sleep(0.5)  # файл налаштувань уже на диску
    finally:
        program.close()

    program = Program(command, home)
    try:
        program.wait("сцену після перезапуску", lambda: program.box(".mark[data-id]"))
        program.press(SETTINGS)
        assert program.js(checked("theme")) == chosen, "програма забула налаштування"
        print("✓ версія правильна, налаштування лишаються після перезапуску")
    finally:
        program.close()


def checked(name: str) -> str:
    return f"document.querySelector('.settings input[name={name}]:checked')?.value"


def unpack(archive: Path, folder: Path) -> Path:
    if sys.platform == "darwin":  # Finder розпаковує так само, із посиланнями всередині .app
        subprocess.run(["ditto", "-x", "-k", archive, folder], check=True)
        return folder / "Omyn" / "Omyn.app" / "Contents" / "MacOS" / "Omyn"
    shutil.unpack_archive(archive, folder)
    return folder / "Omyn" / "Omyn.exe"


def told(home: Path) -> str:
    """Що програма встигла сказати. У Windows вона без консолі, тож усе лише в журналі."""
    data = Path(os.environ["APPDATA"]) if sys.platform == "win32" else home / "Library" / "Application Support"
    files = [file for file in (home / "output.txt", data / "Omyn" / "omyn.log") if file.is_file()]
    return "\n".join(f"{file.name}:\n{file.read_text(encoding='utf-8', errors='replace')[-3000:]}" for file in files)


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("program", type=Path, help="файл програми або архів із нею")
    options.add_argument("--photo", help="куди записати знімок сторінки")
    options.add_argument("--background", action="store_true", help="нічого не показувати на екрані")
    chosen = options.parse_args()
    if sys.platform == "win32" and "CI" not in os.environ:
        options.error("у Windows перевірка змінила б твої налаштування Omyn, тож тут її запускає лише GitHub")
    if chosen.background:
        os.environ.update(IN_BACKGROUND)
    sys.stdout.reconfigure(encoding="utf-8")
    application = QCoreApplication(sys.argv[:1])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        home = Path(folder, "home")
        home.mkdir()
        program = chosen.program.resolve()
        try:
            run([str(unpack(program, Path(folder)) if program.suffix == ".zip" else program)], chosen.photo, home)
        except AssertionError as error:
            print(f"✗ {error}")
            print(told(home))
            return 1
        finally:
            del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
