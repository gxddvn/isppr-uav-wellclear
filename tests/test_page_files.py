import os
import subprocess
import sys

import pytest

from omyn.data.cities import Cities
from omyn.desktop import page_build
from omyn.desktop.page_files import find


@pytest.fixture
def page(tmp_path):
    root = tmp_path / "page"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("сторінка", encoding="utf-8")
    (root / "assets" / "main.js").write_text("", encoding="utf-8")
    (tmp_path / "secret.json").write_text("{}", encoding="utf-8")
    return root


def test_page_gets_its_files(page):
    assert find("/", page) == ((page / "index.html").resolve(), "text/html")
    assert find("/assets/main.js", page) == ((page / "assets" / "main.js").resolve(), "text/javascript")


@pytest.mark.parametrize(
    "address",
    [
        "/../secret.json",
        "/assets/../../secret.json",
        "/no.js",
        "/assets",
        "//etc/passwd",
        "/\\\\host\\share\\a.js",
        "/a\0.js",
    ],
)
def test_page_gets_nothing_else(page, address):
    assert find(address, page) is None


def test_page_gets_maps_of_cities_and_nothing_beside_them(tmp_path):
    (tmp_path / "secret.city.gz").write_bytes(b"")
    cities = Cities(tmp_path)
    path, mime = find("/cities/relation-421866.city.gz", cities=cities)
    assert path.name == "relation-421866.city.gz" and mime == "application/gzip"
    for wrong in ("relation-1.city.gz", "secret.city.gz", "../secret.city.gz", "relation-421866", ""):
        assert find(f"/cities/{wrong}", cities=cities) is None


@pytest.fixture
def source(tmp_path, monkeypatch):
    """Текст сторінки й записані виклики npm замість справжніх."""
    source = tmp_path / "ui"
    (source / "node_modules").mkdir(parents=True)
    for name in ("package.json", "package-lock.json", "main.tsx"):
        (source / name).write_text("", encoding="utf-8")
    calls = []
    monkeypatch.setattr(page_build, "_npm", lambda *command, source: calls.append(command[0]))
    return source, calls


def test_first_start_installs_and_builds(source, tmp_path):
    folder, calls = source
    page_build.build_if_needed(folder, tmp_path / "page")
    assert calls == ["ci", "run"]


def test_page_is_built_again_only_after_a_change(source, page):
    folder, calls = source
    (folder / "node_modules" / ".package-lock.json").write_text("", encoding="utf-8")
    page_build.build_if_needed(folder, page)
    calls.clear()
    fresh = (folder / "main.tsx").stat().st_mtime + 10
    os.utime(page / "index.html", (fresh, fresh))
    page_build.build_if_needed(folder, page)
    assert calls == []
    os.utime(folder / "main.tsx", (fresh + 10, fresh + 10))
    page_build.build_if_needed(folder, page)
    assert calls == ["run"]


def test_page_is_built_again_after_a_file_is_gone(source, page):
    folder, calls = source
    (folder / "node_modules" / ".package-lock.json").write_text("", encoding="utf-8")
    extra = folder / "state" / "extra.ts"
    extra.parent.mkdir()
    extra.write_text("", encoding="utf-8")
    past = extra.stat().st_mtime - 10
    for path in [*folder.rglob("*"), folder]:
        os.utime(path, (past, past))
    page_build.build_if_needed(folder, page)
    assert calls == []
    os.utime(page / "index.html", (past + 5, past + 5))
    extra.unlink()
    page_build.build_if_needed(folder, page)
    assert calls == ["run"]


def test_ready_program_builds_nothing(tmp_path):
    page_build.build_if_needed(tmp_path / "no such folder", tmp_path / "page")


def test_logic_works_without_the_window():
    """Ядро, сесія й повідомлення мають працювати там, де Qt немає: на сервері перевірок і в браузері."""
    code = "import sys; sys.modules['PySide6'] = None; import omyn.contract.samples, omyn.desktop.session_thread"
    subprocess.run([sys.executable, "-c", code], check=True)
