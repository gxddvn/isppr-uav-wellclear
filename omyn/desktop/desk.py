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
    ChangeSettings,
    CitiesNow,
    DeskCommand,
    DeskRefusal,
    DistrictName,
    Leave,
    NewScene,
    OpenFile,
    ProgramMessage,
    ProjectNow,
    ReadyCity,
    RemoveCity,
    SaveFile,
    SettingsNow,
)
from omyn.core.world import NO_DISTRICTS, Districts, Scenario
from omyn.data import KYIV
from omyn.data.cities import Cities
from omyn.data.project import ENDING, Project, ProjectError, ProjectProblem, moved_to, read_project, write_project
from omyn.data.settings import Language, read_settings, write_settings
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


Done = list[ProgramMessage] | NeedFile | CloseWindow


class Desk:
    def __init__(self, session: Session, cities: Cities, folder: Path, system: Language = Language.UK) -> None:
        """folder — тека програми, system — мова, доки людина не вибрала іншої."""
        self.session = session
        self.cities = cities
        self._folder = folder
        self._system = system
        self._settings = read_settings(folder)
        self._file: Path | None = None  # куди зберігаємо
        self._scene = 0
        self._districts = self._names_of(session.scenario)

    def everything(self) -> list[ProgramMessage]:
        """Для сторінки, яка щойно відкрилася."""
        return [self._settings_now(), self._cities_now(), self._project_now(), *self.session.everything()]

    def execute(self, command: DeskCommand) -> Done:
        """Виконує й каже, що змінилося. Не може — DeskRefused."""
        match command:
            case ChangeSettings():
                return [self._change_settings(command)]
            case RemoveCity(id=id):
                return [self._remove_city(id)]
            case SaveFile(elsewhere=elsewhere):
                # Файл старої програми не перезаписуємо: вона нового не прочитає
                if self._file and self._file.suffix == ENDING and not elsewhere:
                    return self._save(self._file)
                return NeedFile(saving=True, suggested=self._suggested(), then=self._save)
            case NewScene(lose=lose):
                self._keep_unsaved(lose)
                return self._new_scene()
            case OpenFile(lose=lose):
                self._keep_unsaved(lose)
                return NeedFile(saving=False, suggested=self._file, then=self._open)
            case Leave(lose=lose):
                self._keep_unsaved(lose)
                return CloseWindow()

    # --- проєкт ---
    def _keep_unsaved(self, lose: bool) -> None:
        if self.session.unsaved and not lose:
            raise DeskRefused(DeskRefusal.UNSAVED)

    def _new_scene(self) -> list[ProgramMessage]:
        now = self.session.scenario
        return self._show(Scenario(city=now.city, control=self._settings.control), None)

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
        self._file = path
        return [self._project_now(), *self.session.saved()]

    def _suggested(self) -> Path | None:
        if self._file:
            return self._file.with_suffix(ENDING)
        city = self.session.scenario.city
        return Path(city.name.replace("/", "-") + ENDING) if city else None

    def _show(self, scenario: Scenario, file: Path | None) -> list[ProgramMessage]:
        """Інша сцена. Попередній політ на цьому закінчено."""
        city = self.cities.find(scenario.city.id) if scenario.city else None
        if city:
            self.session.load(moved_to(city.info.city, scenario), Districts(city.info.districts))
        else:  # карти цього міста на комп'ютері ще немає: летимо без неї
            self.session.load(scenario, NO_DISTRICTS)
        self._file = file
        self._scene += 1
        self._districts = self._names_of(scenario)
        return [self._project_now(), *self.session.everything()]

    def _project_now(self) -> ProjectNow:
        return ProjectNow(self._file.stem if self._file else None, self._scene, self._districts)

    def _names_of(self, scenario: Scenario) -> tuple[DistrictName, ...]:
        city = self.cities.find(scenario.city.id) if scenario.city else None
        return tuple(DistrictName(one.id, one.name, one.name_en) for one in city.info.districts) if city else ()

    # --- налаштування й міста ---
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
        return SettingsNow(settings.language or self._system, settings.theme, settings.control)

    def _cities_now(self) -> CitiesNow:
        return CitiesNow(tuple(map(ReadyCity.of, self.cities.all())))
