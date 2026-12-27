"""Файли сторінки: які віддаємо вікну і з якої теки."""

from pathlib import Path, PurePosixPath

from omyn.data.cities import Cities

PAGE = Path(__file__).parents[1] / "assets" / "page"  # сюди Vite складає зібрану сторінку

CITIES = "/cities/"  # карти міст лежать окремо: їх завантажує людина

MIME = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
    ".glb": "model/gltf-binary",
}


def find(address: str, root: Path = PAGE, cities: Cities | None = None) -> tuple[Path, str] | None:
    """Файл і його тип за шляхом з адреси. Поза текою сторінки або незнайомого типу — None."""
    if cities and address.startswith(CITIES):
        city = cities.file(address.removeprefix(CITIES))
        return (city, "application/gzip") if city else None
    if "\\" in address or "\0" in address:  # у Windows \\сервер\файл повів би в мережу
        return None
    path = (root / PurePosixPath(address.lstrip("/") or "index.html")).resolve()
    mime = MIME.get(path.suffix)
    if mime is None or not path.is_relative_to(root.resolve()) or not path.is_file():
        return None
    return path, mime
