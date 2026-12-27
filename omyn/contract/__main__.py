"""uv run python -m omyn.contract — створити файли для сторінки з описів у Python."""

from pathlib import Path

from omyn.contract.samples import samples
from omyn.contract.typescript import types

LINK = Path(__file__).parents[2] / "ui" / "link"


def files() -> dict[Path, str]:
    return {LINK / "contract.ts": types(), LINK / "samples.ts": samples()}


if __name__ == "__main__":
    LINK.mkdir(parents=True, exist_ok=True)
    for path, text in files().items():
        path.write_text(text, encoding="utf-8", newline="\n")
        print(path)
