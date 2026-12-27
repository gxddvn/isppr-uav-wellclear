"""
Завантажити заново місто, яке йде разом із програмою:

    uv run python -m omyn.data.cities

Це один запит до Overpass, близько 40 МБ. Нестиснутої відповіді, понад 150 МБ, не беремо: тоді варто спробувати згодом.
Файл лягає в omyn/assets/cities.
"""

from datetime import date

from omyn.data import KYIV
from omyn.data.cities import Cities, Place, Progress, Services
from omyn.data.cities.store import SHIPPED


def show(progress: Progress) -> None:
    share = "" if progress.share is None else f"{progress.share:.0%}"
    print(f"\r{progress.stage:8} {progress.megabytes:6.1f} МБ {share:5}", end="", flush=True)


saved = Cities(SHIPPED).download(Place(KYIV, "Україна", "city"), Services(), show, date.today(), strict=True)
print(f"\n{saved.path}: {saved.megabytes:.1f} МБ, районів {len(saved.info.districts)}")
