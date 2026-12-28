"""
Збирає сторінку перед запуском із коду. У готовій програмі тексту сторінки поруч немає, там вона вже зібрана.
"""

import logging
import shutil
import subprocess
from pathlib import Path

from omyn.desktop.page_files import PAGE

logger = logging.getLogger(__name__)

SOURCE = Path(__file__).parents[2] / "ui"
NOT_SOURCE = {"node_modules", "tests", "site"}  # site — прев'ю для браузера, у програмі його немає


class PageNotBuilt(Exception):
    """Сторінку не зібрано, текст пояснює чому."""


def build_if_needed(source: Path = SOURCE, page: Path = PAGE) -> None:
    if not (source / "package.json").is_file():
        return
    installed = source / "node_modules" / ".package-lock.json"  # npm переписує його після кожного встановлення
    if _older(installed, [source / "package-lock.json"]):
        logger.info("Завантажую бібліотеки сторінки, це лише раз")
        _npm("ci", "--no-audit", "--no-fund", source=source)
    if _older(page / "index.html", _sources(source)):
        logger.info("Збираю сторінку")
        _npm("run", "build", source=source)


def _sources(source: Path) -> list[Path]:
    parts = [part for part in source.iterdir() if part.name not in NOT_SOURCE and not part.name.startswith(".")]
    return [path for part in parts for path in [part, *part.rglob("*")]]  # і теки: з них видно, що файл прибрали


def _older(result: Path, sources: list[Path]) -> bool:
    return not result.is_file() or any(file.stat().st_mtime > result.stat().st_mtime for file in sources)


def _npm(*command: str, source: Path) -> None:
    npm = shutil.which("npm")  # у Windows це npm.cmd, без повного шляху його не знайти
    if npm is None:
        raise PageNotBuilt("Щоб зібрати сторінку, потрібен Node.js 22.12 або новіший: https://nodejs.org")
    done = subprocess.run(
        [npm, *command], cwd=source, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if done.returncode:
        raise PageNotBuilt(f"npm {command[0]} не вдалося:\n{done.stdout}{done.stderr}")
