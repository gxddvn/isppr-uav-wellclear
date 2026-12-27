"""
Усе, що не політ і не правки сцени: налаштування й карти міст.

Працює в потоці сесії: команди сторінки виконуються по черзі, одна не застає іншу посередині. Qt тут немає.
"""

import logging
from dataclasses import replace
from pathlib import Path

from omyn.contract import (
    ChangeSettings,
    CitiesNow,
    DeskCommand,
    DeskRefusal,
    ProgramMessage,
    ReadyCity,
    RemoveCity,
    SettingsNow,
)
from omyn.data.cities import Cities
from omyn.data.settings import Language, read_settings, write_settings
from omyn.session import Session

logger = logging.getLogger(__name__)


class DeskRefused(Exception):
    """Не виконано, і нічого не змінилося."""

    def __init__(self, reason: DeskRefusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


class Desk:
    def __init__(self, session: Session, cities: Cities, folder: Path, system: Language = Language.UK) -> None:
        """folder — тека програми, system — мова, доки людина не вибрала іншої."""
        self.session = session
        self.cities = cities
        self._folder = folder
        self._system = system
        self._settings = read_settings(folder)

    def everything(self) -> list[ProgramMessage]:
        """Для сторінки, яка щойно відкрилася."""
        return [self._settings_now(), self._cities_now()]

    def execute(self, command: DeskCommand) -> list[ProgramMessage]:
        """Виконує й каже, що змінилося. Не може — DeskRefused."""
        match command:
            case ChangeSettings():
                return [self._change_settings(command)]
            case RemoveCity(id=id):
                return [self._remove_city(id)]

    def _change_settings(self, command: ChangeSettings) -> SettingsNow:
        given = {name: getattr(command, name) for name in ("language", "theme", "control")}
        settings = replace(self._settings, **{name: value for name, value in given.items() if value is not None})
        try:
            write_settings(self._folder, settings)
        except OSError as error:
            logger.warning("Налаштування не записано", exc_info=True)
            raise DeskRefused(DeskRefusal.CANNOT_WRITE) from error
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
            raise DeskRefused(DeskRefusal.CANNOT_WRITE) from error
        return self._cities_now()

    def _settings_now(self) -> SettingsNow:
        settings = self._settings
        return SettingsNow(settings.language or self._system, settings.theme, settings.control)

    def _cities_now(self) -> CitiesNow:
        return CitiesNow(tuple(map(ReadyCity.of, self.cities.all())))
