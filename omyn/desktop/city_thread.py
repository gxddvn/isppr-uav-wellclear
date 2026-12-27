"""
Пошук і завантаження міст у фоні: вікно й політ на інтернет не чекають.

Кожна робота йде в окремому потоці. «Скасувати» діє одразу: робота, яка ще чекає на сервер, закінчиться сама, а її
результат уже нікому не потрібен. Qt тут немає, тож усе можна перевірити без вікна.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from omyn.data.cities import (
    Cancelled,
    Cities,
    CityError,
    CityProblem,
    Place,
    Progress,
    SavedCity,
    Services,
    Watch,
    recognised,
    search,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Found:
    text: str
    places: tuple[Place, ...]


@dataclass(frozen=True, slots=True)
class Loading:
    place: Place
    progress: Progress


@dataclass(frozen=True, slots=True)
class Loaded:
    city: SavedCity


@dataclass(frozen=True, slots=True)
class Failed:
    """Чому не вдалося. asked — що шукали або що завантажували."""

    asked: str | Place
    problem: CityProblem


CityNews = Found | Loading | Loaded | Failed


class CityThread:
    def __init__(self, cities: Cities, services: Services, deliver: Callable[[CityNews], None]) -> None:
        """deliver викликаємо з фонового потоку."""
        self._cities = cities
        self._services = services
        self._deliver = deliver
        self._search = threading.Event()  # встановлено — ця робота вже не потрібна
        self._download = threading.Event()

    def search(self, text: str, language: str = "uk") -> None:
        """Попередній пошук, який ще не відповів, забуваємо."""
        self._search.set()
        self._search = unwanted = threading.Event()

        def work(watch: Watch) -> Found:
            return Found(text, search(text, self._services, watch, language))

        self._start(work, text, unwanted, lambda progress: None)

    def download(self, place: Place) -> None:
        """Завантажуємо по одному місту: нове скасовує попереднє."""
        self.cancel()
        self._download = unwanted = threading.Event()

        def work(watch: Watch) -> Loaded:
            known = recognised(place, self._services, watch)
            return Loaded(self._cities.download(known, self._services, watch, date.today()))

        self._start(work, place, unwanted, lambda progress: self._deliver(Loading(place, progress)))

    def cancel(self) -> None:
        """Зупинити завантаження. Нових повідомлень про нього не буде."""
        self._download.set()

    def _start(
        self,
        work: Callable[[Watch], CityNews],
        asked: str | Place,
        unwanted: threading.Event,
        tell: Callable[[Progress], None],
    ) -> None:
        def watch(progress: Progress) -> None:
            if unwanted.is_set():
                raise Cancelled
            tell(progress)

        def run() -> None:
            news: CityNews
            try:
                news = work(watch)
            except Cancelled:
                return
            except CityError as error:
                logger.warning("Місто: %s", error)
                news = Failed(asked, error.problem)
            except Exception:
                logger.exception("Помилка в роботі з містами")
                news = Failed(asked, CityProblem.SERVICE_FAILED)
            if not unwanted.is_set():
                self._deliver(news)

        threading.Thread(target=run, name="city", daemon=True).start()
