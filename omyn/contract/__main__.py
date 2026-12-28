"""uv run python -m omyn.contract — створити файли для сторінки з описів у Python і записати польоти для прев'ю."""

from pathlib import Path

from omyn.contract import recordings
from omyn.contract.samples import samples
from omyn.contract.typescript import types
from omyn.data.demos import Demo

PAGE = Path(__file__).parents[2] / "ui"
LINK = PAGE / "link"
FLIGHTS = PAGE / "site" / "flights"


def files() -> dict[Path, str]:
    return {LINK / "contract.ts": types(), LINK / "samples.ts": samples()}


def flight(demo: Demo) -> Path:
    return FLIGHTS / f"{demo}.flight.gz"


if __name__ == "__main__":
    for folder in (LINK, FLIGHTS):
        folder.mkdir(parents=True, exist_ok=True)
    for path, text in files().items():
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path)
    for demo in Demo:
        path, recorded = flight(demo), recordings.text(demo)
        # Стискають у різних системах трохи по-різному: той самий політ не переписуємо
        if not path.is_file() or recordings.unpacked(path.read_bytes()) != recorded:
            path.write_bytes(recordings.packed(recorded))
        print(path)
