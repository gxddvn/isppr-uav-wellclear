"""
Усе, що не політ і не правки сцени: файли проєктів, налаштування й карти міст.

Працює в потоці сесії: команди сторінки виконуються по черзі, одна не застає іншу посередині. Qt тут немає. Коли
потрібне системне вікно, повертаємо прохання до вікна програми, а далі працюємо, коли людина відповість.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from omyn.contract import (
    CancelDownload,
    ChangeSettings,
    CitiesFound,
    CitiesNow,
    DeskCommand,
    DeskRefusal,
    DistrictName,
    Download,
    DownloadCity,
    FindCity,
    FoundCity,
    Leave,
    NewScene,
    OpenDemo,
    OpenFile,
    OpenOutside,
    Outside,
    ProgramMessage,
    ProjectNow,
    ReadyCity,
    RemoveCity,
    SaveFile,
    SettingsNow,
)
from omyn.core.world import NO_DISTRICTS, City, Districts, Scenario
from omyn.data import KYIV
from omyn.data.cities import Cities, Place, Progress, SavedCity
from omyn.data.demos import DEMOS, Demo
from omyn.data.project import ENDING, Project, ProjectError, ProjectProblem, moved_to, read_project, write_project
from omyn.data.settings import Language, read_settings, write_settings
from omyn.desktop.city_thread import CityNews, CityThread, Failed, Found, Loaded, Loading
from omyn.session import Session

logger = logging.getLogger(__name__)


class DeskRefused(Exception):
    """Не виконано, і нічого не змінилося."""

    def __init__(self, reason: DeskRefusal | ProjectProblem) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class NeedFile:
    """Без людини далі не можна: вона вибирає файл у системному вікні."""

    saving: bool
    suggested: Path | None  # лише назва — теку вибирає вікно
    then: Callable[[Path], list[ProgramMessage]]


@dataclass(frozen=True, slots=True)
class CloseWindow:
    """Можна закривати."""


@dataclass(frozen=True, slots=True)
class ShowOutside:
    """Відкрити щось поза вікном програми."""

    what: Outside


Done = list[ProgramMessage] | NeedFile | CloseWindow | ShowOutside


class Desk:
    def __init__(self, session: Session, cities: Cities, folder: Path, system: Language = Language.UK) -> None:
        """folder — тека програми, system — мова, доки людина не вибрала іншої."""
        self.session = session
        self.cities = cities
        self._folder = folder
        self._system = system
        self._settings = read_settings(folder)
        self._file: Path | None = None  # куди зберігаємо
        self._demo: Demo | None = None
        self._scene = 0
        self._districts = self._names_of(session.scenario)
        self._online = CityThread(cities, self._settings.services, lambda news: None)
        self._found: dict[str, Place] = {}  # що знайшов останній пошук: за номером звідси й завантажуємо
        self._asked: Place | None = None  # що завантажували востаннє: «Ще раз» діє й після іншого пошуку
        self._awaited: str | None = None  # карту якого міста завантажуємо

    def go_online(self, deliver: Callable[[CityNews], None]) -> None:
        """Пошук і завантаження йдуть у фоні. deliver викликаємо звідти, а новини мають повернутися сюди, у hear."""
        self._online = CityThread(self.cities, self._settings.services, deliver)

    def everything(self) -> list[ProgramMessage]:
        """Для сторінки, яка щойно відкрилася."""
        return [self._settings_now(), self._cities_now(), self._project_now(), *self.session.everything()]

    def execute(self, command: DeskCommand) -> Done:
        """Виконує й каже, що змінилося. Не може — DeskRefused."""
        match command:
            case ChangeSettings():
                return [self._change_settings(command)]
            case FindCity(text=text):
                self._online.search(text, self._language)
                return []
            case DownloadCity(id=id):
                self._asked = self._place(id)
                self._online.download(self._asked)
                self._awaited = id
                return []
            case CancelDownload():
                self._online.cancel()
                self._awaited = None
                return []
            case RemoveCity(id=id):
                return [self._remove_city(id)]
            case SaveFile(elsewhere=elsewhere):
                # Файл старої програми не перезаписуємо: вона нового не прочитає
                if self._file and self._file.suffix == ENDING and not elsewhere:
                    return self._save(self._file)
                return NeedFile(saving=True, suggested=self._suggested(), then=self._save)
            case NewScene(city=city, lose=lose):
                place = self._saved_city(city) if city else self.session.scenario.city
                self._keep_unsaved(lose)
                return self._show(Scenario(city=place, control=self._settings.control), None)
            case OpenDemo(demo=demo, lose=lose):
                self._keep_unsaved(lose)
                return self._show(replace(DEMOS[demo], control=self._settings.control), None, demo)
            case OpenFile(lose=lose):
                self._keep_unsaved(lose)
                return NeedFile(saving=False, suggested=self._file, then=self._open)
            case OpenOutside(what=what):
                return ShowOutside(what)
            case Leave(lose=lose):
                self._keep_unsaved(lose)
                return CloseWindow()

    # --- проєкт ---
    def _keep_unsaved(self, lose: bool) -> None:
        if self.session.unsaved and not lose:
            raise DeskRefused(DeskRefusal.UNSAVED)

    def _open(self, path: Path) -> list[ProgramMessage]:
        kyiv = self.cities.find(KYIV.id)
        try:
            project = read_project(path, kyiv.info.districts if kyiv else ())
        except ProjectError as error:
            logger.warning("Проєкт %s не відкрито: %s", path, error)
            raise DeskRefused(error.problem) from error
        return self._show(project.scenario, path)

    def _save(self, path: Path) -> list[ProgramMessage]:
        try:
            write_project(path, Project(path.stem, self.session.scenario))
        except ProjectError as error:
            logger.warning("Проєкт %s не записано", path, exc_info=True)
            raise DeskRefused(error.problem) from error
        self._file, self._demo = path, None
        return [self._project_now(), *self.session.saved()]

    def _suggested(self) -> Path | None:
        if self._file:
            return self._file.with_suffix(ENDING)
        city = self.session.scenario.city
        return Path(city.name.replace("/", "-") + ENDING) if city else None

    def _show(self, scenario: Scenario, file: Path | None, demo: Demo | None = None) -> list[ProgramMessage]:
        """Інша сцена. Попередній політ на цьому закінчено."""
        city = self.cities.find(scenario.city.id) if scenario.city else None
        if city:
            self.session.load(moved_to(city.info.city, scenario), Districts(city.info.districts))
        else:  # карти цього міста на комп'ютері ще немає: летимо без неї
            self.session.load(scenario, NO_DISTRICTS)
        self._file, self._demo = file, demo
        self._scene += 1
        self._districts = self._names_of(scenario)
        return [self._project_now(), *self.session.everything()]

    def _project_now(self) -> ProjectNow:
        return ProjectNow(self._file.stem if self._file else None, self._scene, self._districts, self._demo)

    def _names_of(self, scenario: Scenario) -> tuple[DistrictName, ...]:
        city = self.cities.find(scenario.city.id) if scenario.city else None
        return tuple(DistrictName(one.id, one.name, one.name_en) for one in city.info.districts) if city else ()

    # --- налаштування й міста ---
    def hear(self, news: CityNews) -> list[ProgramMessage]:
        """Відповідь інтернету, яка прийшла згодом. Про скасоване завантаження новина могла вже бути в дорозі."""
        match news:
            case Found(text=text, places=places):
                self._found = {place.city.id: place for place in places}
                cities = tuple(FoundCity(one.city.id, one.city.name, one.region) for one in places)
                return [CitiesFound(text, cities)]
            case Loading(place=place) | Failed(asked=Place() as place) if place.city.id != self._awaited:
                return []
            case Loading(place=place, progress=Progress(stage, megabytes, share)):
                return [Download(place.city.id, place.city.name, stage, round(megabytes, 1), share)]
            case Loaded(city=saved):
                updates = [self._cities_now(), *self._unfold(saved)]
                if saved.info.city.id != self._awaited:
                    return updates
                self._awaited = None
                return [*updates, Download(saved.info.city.id, saved.info.city.name, None, round(saved.megabytes, 1))]
            case Failed(asked=Place() as place, problem=problem):
                return [Download(place.city.id, place.city.name, None, problem=problem)]
            case Failed(asked=str() as text, problem=problem):
                return [CitiesFound(text, (), problem)]
        raise AssertionError(f"невідома новина: {news}")

    def _place(self, id: str) -> Place:
        """Що завантажувати. Центр міста, у якому стоїть сцена, не міняється: від нього пораховано її координати."""
        here = self.session.scenario.city
        place = self._found.get(id) or (self._asked if self._asked and self._asked.city.id == id else None)
        if here and here.id == id:
            return replace(place or Place(here), city=here)
        if place is None:
            raise DeskRefused(DeskRefusal.NO_SUCH_CITY)
        return place

    def _saved_city(self, id: str) -> City:
        saved = self.cities.find(id)
        if saved is None:
            raise DeskRefused(DeskRefusal.NO_SUCH_CITY)
        return saved.info.city

    def _unfold(self, saved: SavedCity) -> list[ProgramMessage]:
        """Карту завантажено для сцени, яка вже відкрита без неї."""
        city = self.session.scenario.city
        if city is None or city.id != saved.info.city.id or self._districts:
            return []
        self._districts = self._names_of(self.session.scenario)
        return [self._project_now(), *self.session.learn(Districts(saved.info.districts))]

    @property
    def _language(self) -> Language:
        return self._settings.language or self._system

    def _change_settings(self, command: ChangeSettings) -> SettingsNow:
        given = {name: getattr(command, name) for name in ("language", "theme", "control")}
        settings = replace(self._settings, **{name: value for name, value in given.items() if value is not None})
        try:
            write_settings(self._folder, settings)
        except OSError as error:
            logger.warning("Налаштування не записано", exc_info=True)
            raise DeskRefused(ProjectProblem.CANNOT_WRITE) from error
        self._settings = settings
        return self._settings_now()

    def _remove_city(self, id: str) -> CitiesNow:
        city = self.session.scenario.city
        if city and city.id == id:
            raise DeskRefused(DeskRefusal.CITY_IN_USE)
        try:
            self.cities.remove(id)
        except OSError as error:
            logger.warning("Карту %s не видалено", id, exc_info=True)
            raise DeskRefused(ProjectProblem.CANNOT_WRITE) from error
        return self._cities_now()

    def _settings_now(self) -> SettingsNow:
        settings = self._settings
        return SettingsNow(self._language, settings.theme, settings.control)

    def _cities_now(self) -> CitiesNow:
        return CitiesNow(tuple(map(ReadyCity.of, self.cities.all())))
