"""Міста на диску: ті, що йдуть разом із програмою, і завантажені людиною."""

import logging
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from omyn.data.cities.city_map import CityInfo, drawn, read_info
from omyn.data.cities.overpass import elements, load
from omyn.data.cities.problems import CityError, CityProblem
from omyn.data.cities.search import Place, is_place
from omyn.data.cities.service import Progress, Services, Stage, Watch
from omyn.data.files import write_whole

logger = logging.getLogger(__name__)

SHIPPED = Path(__file__).parents[2] / "assets" / "cities"
ENDING = ".city.gz"


@dataclass(frozen=True, slots=True)
class SavedCity:
    info: CityInfo
    path: Path
    megabytes: float
    shipped: bool  # іде разом із програмою, видалити не можна


class Cities:
    def __init__(self, folder: Path, shipped: Path = SHIPPED) -> None:
        """folder — тека програми в системі. Може ще не існувати."""
        self._folder = folder
        self._shipped = shipped

    def all(self) -> tuple[SavedCity, ...]:
        """Спершу ті, що йдуть разом із програмою, далі за абеткою."""
        cities: dict[str, SavedCity] = {}
        for folder in (self._folder, self._shipped):  # завантажене людиною новіше за те, що було з програмою
            for path in folder.glob(f"*{ENDING}"):
                if city := self._read(path):
                    known = cities.setdefault(city.info.city.id, city)
                    if city.shipped and known is not city:
                        cities[city.info.city.id] = replace(known, shipped=True)
        return tuple(sorted(cities.values(), key=lambda one: (not one.shipped, one.info.city.name)))

    def find(self, id: str) -> SavedCity | None:
        """None — місто ще не завантажено або його файл зламано."""
        if not is_place(id):
            return None
        paths = [folder / _file_name(id) for folder in (self._folder, self._shipped)]
        return next((city for path in paths if path.is_file() and (city := self._read(path))), None)

    def file(self, name: str) -> Path | None:
        """Файл міста за назвою, якою його просить сторінка: relation-421866.city.gz."""
        city = self.find(name.removesuffix(ENDING).replace("-", "/", 1)) if name.endswith(ENDING) else None
        return city.path if city else None

    def download(
        self, place: Place, services: Services, watch: Watch, today: date, *, strict: bool = False
    ) -> SavedCity:
        """
        Завантажує місто й кладе на диск. Триває від секунди до кількох хвилин, тому не в потоці вікна чи сесії.
        strict — не брати нестиснутої відповіді, навіть коли іншої немає.

        Центр уже завантаженого міста не міняється: від нього пораховано всі збережені проєкти.
        """
        if known := self.find(place.city.id):
            place = replace(place, city=replace(place.city, center=known.info.city.center))
        content = drawn(place, elements(load(place, services, watch, strict=strict), watch), today)
        watch(Progress(Stage.PREPARE, len(content) / 1e6, 1.0))  # остання мить, щоб скасувати
        path = self._folder / _file_name(place.city.id)
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            write_whole(path, content)
        except OSError as error:
            raise CityError(CityProblem.CANNOT_WRITE, str(error)) from error
        saved = self.find(place.city.id)
        assert saved is not None  # щойно записали
        return saved

    def remove(self, id: str) -> None:
        """Видаляє завантажене. Те, що йде разом із програмою, лишається."""
        if is_place(id):
            (self._folder / _file_name(id)).unlink(missing_ok=True)

    def _read(self, path: Path) -> SavedCity | None:
        try:
            info = read_info(path)
            return SavedCity(info, path, path.stat().st_size / 1e6, path.parent == self._shipped)
        except (OSError, ValueError):
            logger.warning("Файл міста зламано: %s", path, exc_info=True)
            return None


def _file_name(id: str) -> str:
    return id.replace("/", "-") + ENDING
