# Що входить у зібрану програму. Файл читає PyInstaller, а запускає його build.py
import re
import sys
from importlib.metadata import distribution
from pathlib import Path

from PyInstaller.depend.bindepend import get_imports

ROOT = Path(SPECPATH).parent
BUILD = ROOT / "build"
NAME = "Omyn"
VERSION = distribution("omyn").version
LANGUAGES = ("en-US", "uk")  # меню й підказки самого рушія; усі 53 мови зайняли б десятки мегабайтів

parts = Analysis(
    [str(ROOT / "omyn" / "__main__.py")],
    pathex=[str(ROOT)],
    datas=[
        (str(ROOT / "omyn" / "assets" / "page"), "omyn/assets/page"),
        (str(ROOT / "omyn" / "assets" / "cities"), "omyn/assets/cities"),
        (str(ROOT / "omyn" / "assets" / "icon.png"), "omyn/assets"),
        (str(BUILD / "licenses"), "omyn/assets/licenses"),
    ],
    excludes=["mypy", "pytest", "tkinter", "sqlite3", "setuptools"],
)


def needed(name):
    """
    Разом із вікном PyInstaller бере все, що є в Qt: елементи на мові QML, екранну клавіатуру, переклади. Програмі
    вони не потрібні, а частина з них ще й має ліцензію GPL.
    """
    if "/qtwebengine_locales/" in name:
        return Path(name).stem in LANGUAGES
    if ".dist-info/" in name:  # про пакет досить знати версію, а решта файлів пам'ятає, з якої теки його поставили
        return name.endswith("/METADATA")
    if name.endswith("/qtwebengine_devtools_resources.pak"):
        return False
    return not re.search("/(qml|qmltooling|translations|platforminputcontexts|position)/", name)


def qt_library(name):
    """QtCore для файлу QtCore.framework/… на Mac чи Qt6Core.dll у Windows. Не бібліотека Qt — None."""
    found = re.search(r"(?:^|/)Qt6?(\w+)(?:\.framework/.*|\.dll)$|^Qt(\w+)$", name)
    return found and (found[1] or found[2])


def linked(binaries):
    """Бібліотеки Qt, на які посилається хоч щось із потрібного, прямо чи через інші бібліотеки."""
    libraries = {}
    queue = []
    for name, source, kind in binaries:
        if kind == "SYMLINK":
            continue
        if library := qt_library(name):
            libraries.setdefault(library, []).append(source)
        else:
            queue.append(source)
    found = set()
    while queue:
        for name, _ in get_imports(queue.pop()):
            library = qt_library(name.replace("\\", "/"))
            if library in libraries and library not in found:
                found.add(library)
                queue += libraries[library]
    return found


def clean(entries):
    return [(name.replace("\\", "/"), source, kind) for name, source, kind in entries]


binaries = [entry for entry in clean(parts.binaries) if needed(entry[0])]
libraries = linked(binaries)
print("Бібліотеки Qt:", ", ".join(sorted(libraries)))
parts.binaries = [entry for entry in binaries if qt_library(entry[0]) in {None, *libraries}]
parts.datas = [entry for entry in clean(parts.datas) if needed(entry[0]) and qt_library(entry[0]) in {None, *libraries}]


def properties():
    """Що Windows покаже у властивостях файлу."""
    from PyInstaller.utils.win32 import versioninfo as v  # поза Windows не імпортується

    numbers = (*map(int, VERSION.split(".")), 0)
    words = {"FileDescription": NAME, "ProductName": NAME, "ProductVersion": VERSION, "LegalCopyright": "gxddvn"}
    english = v.StringTable("040904B0", [v.StringStruct(*pair) for pair in words.items()])
    kids = [v.StringFileInfo([english]), v.VarFileInfo([v.VarStruct("Translation", [0x0409, 1200])])]
    return v.VSVersionInfo(ffi=v.FixedFileInfo(filevers=numbers, prodvers=numbers), kids=kids)


program = EXE(
    PYZ(parts.pure),
    parts.scripts,
    exclude_binaries=True,
    name=NAME,
    console=False,
    upx=False,
    icon=str(BUILD / "icon.ico"),
    version=properties() if sys.platform == "win32" else None,
)
folder = COLLECT(program, parts.binaries, parts.datas, name=NAME, upx=False)

if sys.platform == "darwin":
    BUNDLE(
        folder,
        name=f"{NAME}.app",
        icon=str(BUILD / "icon.icns"),
        bundle_identifier="io.github.gxddvn.omyn",
        version=VERSION,
        info_plist={
            "LSMinimumSystemVersion": "14.4",  # стільки просить Qt WebEngine
            "LSApplicationCategoryType": "public.app-category.education",
            "CFBundleLocalizations": ["uk", "en"],  # щоб системні вікна були мовою людини
            "NSHighResolutionCapable": True,
        },
    )
