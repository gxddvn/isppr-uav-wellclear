"""Частини програми знають лише тих, кого дозволено. Таблиця — з CONTRIBUTING.md, змінюємо її свідомо."""

import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
PROGRAM = ROOT / "omyn"
PAGE = ROOT / "ui"

# частина → які інші частини може знати
PYTHON = {
    "core": set(),
    "session": {"core"},
    "data": {"core"},
    "contract": {"core", "session", "data"},
    "desktop": {"core", "session", "data", "contract"},
}
LIBRARIES = {
    "core": {"numpy"},
    "session": set(),
    "data": {"pydantic"},
    "contract": {"pydantic"},
    "desktop": {"PySide6"},
}
CLOSED = {"core", "session"}  # ні файлів, ні інтернету, ні JSON: лише ці частини стандартної бібліотеки
CALCULATIONS = {"bisect", "collections", "dataclasses", "enum", "functools", "heapq", "itertools", "math", "typing"}

TYPESCRIPT = {
    "link": set(),
    "theme": set(),
    "texts": set(),
    "state": {"link"},
    "scene": {"state", "theme", "texts"},
    "panels": {"state", "theme", "texts"},
    # Прев'ю складено з частин програми. start і vite.config — спільне для обох сторінок
    "site": {"link", "state", "scene", "panels", "theme", "texts", "start", "vite.config.ts"},
}


def python_imports(file: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{file}: імпортуємо лише повною назвою, omyn.…"
            names |= {f"{node.module}.{alias.name}" for alias in node.names}
    return names


def page_imports(file: Path) -> set[Path]:
    """Теки й файли сторінки, на які посилається файл. Бібліотеки з npm сюди не входять."""
    addresses = re.findall(r"""(?:from|import)\s*\(?\s*["'](\.[^"']*)["']""", file.read_text(encoding="utf-8"))
    return {(file.parent / address).resolve().relative_to(PAGE) for address in addresses}


def test_every_part_is_in_the_table():
    def parts(root: Path, pattern: str) -> set[str]:
        return {folder.name for folder in root.iterdir() if folder.is_dir() and any(folder.rglob(pattern))}

    assert parts(PROGRAM, "*.py") - {"__pycache__"} == set(PYTHON)
    assert parts(PAGE, "*.ts*") - {"node_modules", "tests"} == set(TYPESCRIPT)


@pytest.mark.parametrize("part", PYTHON)
def test_python_part_knows_only_allowed(part):
    for file in (PROGRAM / part).rglob("*.py"):
        for name in python_imports(file):
            library, *rest = name.split(".")
            if library == "omyn":
                assert rest[0] in PYTHON[part] | {part}, f"{file.relative_to(ROOT)} не може знати {name}"
            elif library in sys.stdlib_module_names:
                assert part not in CLOSED or library in CALCULATIONS, f"{file.relative_to(ROOT)} не може знати {name}"
            else:
                assert library in LIBRARIES[part], f"{file.relative_to(ROOT)} не може знати {name}"


@pytest.mark.parametrize("part", CLOSED)
def test_closed_part_opens_no_files(part):
    for file in (PROGRAM / part).rglob("*.py"):
        names = {
            node.id for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))) if isinstance(node, ast.Name)
        }
        assert not names & {"open", "__import__", "exec", "eval"}, file.relative_to(ROOT)


@pytest.mark.parametrize("part", TYPESCRIPT)
def test_page_part_knows_only_allowed(part):
    for file in (PAGE / part).rglob("*.ts*"):
        for path in page_imports(file):
            assert path.parts[0] in TYPESCRIPT[part] | {part}, f"{file.relative_to(ROOT)} не може знати {path}"


def test_program_knows_nothing_about_the_site():
    """Прев'ю й записані польоти в програму не потрапляють: її сторінка на них не посилається."""
    for file in PAGE.glob("*.ts*"):
        assert not {path for path in page_imports(file) if path.parts[0] == "site"}, file


def test_page_has_no_internet_addresses():
    for file in [*PAGE.glob("*.*"), *(file for part in TYPESCRIPT for file in (PAGE / part).rglob("*.*"))]:
        if file.suffix in {".ts", ".tsx", ".css", ".html"}:
            assert not re.search(r"(?:https?|wss?)://", file.read_text(encoding="utf-8")), file


def test_the_check_itself_sees_violations(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import os.path\nfrom omyn.desktop import window\n", encoding="utf-8")
    assert python_imports(bad) == {"os.path", "omyn.desktop.window"}
