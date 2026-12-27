"""
Збирає програму, яка відкривається без Python і без термінала:

    uv run --group build python packaging/build.py

З'являться тека dist/Omyn і архів dist/Omyn-Mac.zip або dist/Omyn-Windows.zip. Кожна система збирає лише для себе,
тому файли для релізу робить GitHub: .github/workflows/ci.yml.
"""

import re
import shutil
import ssl
import subprocess
import sys
import sysconfig
from collections.abc import Iterator
from importlib.metadata import Distribution, distribution
from pathlib import Path

import icons

from omyn.desktop.about import LICENSES, VERSION
from omyn.desktop.page_build import build_if_needed
from omyn.desktop.page_files import PAGE

ROOT = Path(__file__).parents[1]
BUILD = ROOT / "build"  # усе проміжне
READY = ROOT / "dist" / "Omyn"  # те, що отримає людина
MAC = sys.platform == "darwin"
SYSTEM = "Mac" if MAC else "Windows"

# Ці частини Qt можна брати лише під GPL, а програма має ліцензію Apache: https://doc.qt.io/qt-6/licensing.html
ONLY_GPL = [
    "CanvasPainter", "Charts", "Coap", "DataVisualization", "Graphs", "Grpc", "HttpServer", "Lottie", "Mqtt",
    "NetworkAuth", "QmlCompiler", "Quick3D", "QuickTimeline", "VirtualKeyboard", "WaylandCompositor",
]  # fmt: skip
SYSTEM_CERTIFICATES = "/private/etc/ssl/cert.pem"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if MAC:
        # Python з python.org шукає сертифікати у своїй теці, якої в людини немає, і міста не завантажилися б.
        # Python від uv бере системні
        found = ssl.get_default_verify_paths().openssl_cafile
        assert found == SYSTEM_CERTIFICATES, f"збирати треба з Python від uv, а цей шукає сертифікати в {found}"
    build_if_needed()
    for folder in (BUILD, READY.parent):
        shutil.rmtree(folder, ignore_errors=True)
    collect_licenses(BUILD / "licenses")
    (BUILD / "icon.ico").write_bytes(icons.ico())
    (BUILD / "icon.icns").write_bytes(icons.icns())
    spec = ROOT / "packaging" / "omyn.spec"
    options = ["--noconfirm", "--workpath", BUILD / "work", "--distpath", BUILD / "program"]
    subprocess.run([sys.executable, "-m", "PyInstaller", *options, spec], cwd=ROOT, check=True)
    if MAC:
        READY.mkdir(parents=True)
        shutil.move(BUILD / "program" / "Omyn.app", READY)
    else:
        shutil.move(BUILD / "program" / "Omyn", READY)
    shutil.copy(ROOT / "packaging" / "readme" / f"{SYSTEM}.txt", READY / "README.txt")
    check()
    archive = pack()
    print(f"✓ {archive.relative_to(ROOT)}: {megabytes(archive)} МБ, на диску {megabytes(READY)} МБ")
    return 0


def collect_licenses(folder: Path) -> None:
    """Тексти ліцензій усього, що потрапляє у збірку. Qt і Chromium лежать у git, решту беремо зі встановленого."""
    shutil.copytree(LICENSES, folder)
    shutil.copy(ROOT / "LICENSE", folder / "omyn.txt")
    shutil.copy(ROOT / "NOTICE", folder / "NOTICE.txt")
    shutil.copy(PAGE / "licenses.md", folder / "page.txt")
    python = [Path(sysconfig.get_path("stdlib"), "LICENSE.txt"), Path(sys.base_prefix, "LICENSE.txt")]
    shutil.copy(next(file for file in python if file.is_file()), folder / "python.txt")
    for library in libraries("omyn"):
        name = library.metadata["Name"].lower()
        if name.startswith(("pyside6", "shiboken6")):
            continue  # у колесах Qt текстів немає, вони лежать у git
        texts = [library.locate_file(file) for file in library.files or [] if ".dist-info/licenses/" in file.as_posix()]
        assert texts, f"немає тексту ліцензії: {name}"
        whole = "\n\n".join(Path(str(text)).read_text(encoding="utf-8") for text in sorted(texts, key=str))
        (folder / f"{name}.txt").write_text(whole, encoding="utf-8")


def libraries(name: str) -> Iterator[Distribution]:
    """Усе, що потрібно програмі, разом із тим, що потрібно її бібліотекам."""
    seen = {name}
    queue = [name]
    while queue:
        for need in distribution(queue.pop()).requires or []:
            library = re.split(r"[^\w.-]", need)[0]
            if "extra ==" in need or library in seen:
                continue
            seen.add(library)
            queue.append(library)
            yield distribution(library)


def check() -> None:
    """Чи не потрапило у збірку зайве й чи ціла вона."""
    names = [str(file.relative_to(READY)) for file in READY.rglob("*")]
    foreign = [name for name in names if any(f"qt{part}" in plain(name) for part in map(str.lower, ONLY_GPL))]
    assert not foreign, f"ці частини Qt лише під GPL: {foreign}"
    if MAC:
        app = READY / "Omyn.app"
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)


def plain(name: str) -> str:
    return name.lower().replace("qt6", "qt").replace("_", "")


def pack() -> Path:
    archive = READY.with_name(f"Omyn-{SYSTEM}.zip")
    if MAC:  # shutil загубив би посилання всередині .app, і macOS назвала б її пошкодженою
        subprocess.run(["ditto", "-c", "-k", "--norsrc", "--keepParent", READY, archive], check=True)
    else:
        shutil.make_archive(str(archive.with_suffix("")), "zip", READY.parent, READY.name)
    return archive


def megabytes(path: Path) -> int:
    files = [path] if path.is_file() else [file for file in path.rglob("*") if file.is_file() and not file.is_symlink()]
    return round(sum(file.stat().st_size for file in files) / 1e6)


if __name__ == "__main__":
    print(f"Omyn {VERSION}")
    sys.exit(main())
