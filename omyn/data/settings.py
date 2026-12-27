"""Налаштування програми: файл settings.json у її теці. Те, що стосується однієї сцени, лежить у файлі проєкту."""

import logging
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from pydantic import TypeAdapter

from omyn.core.world import Control
from omyn.data.cities import Services
from omyn.data.files import write_whole

logger = logging.getLogger(__name__)

NAME = "settings.json"


class Language(StrEnum):
    UK = "uk"
    EN = "en"


class Theme(StrEnum):
    LIGHT = "light"
    BLUE = "blue"


@dataclass(frozen=True, slots=True)
class Settings:
    language: Language | None = None  # None — ще не вибрали, тоді мова системи
    theme: Theme = Theme.LIGHT
    control: Control = Control.ADVISE  # хто маневрує в новій сцені
    services: Services = Services()


FILE: TypeAdapter[Settings] = TypeAdapter(Settings)


def language_of(system: list[str]) -> Language:
    """Мова для першого запуску. system — мови системи, перша головна: ["uk-UA", "en-US"]."""
    return Language.UK if system and system[0].lower().startswith("uk") else Language.EN


def read_settings(folder: Path) -> Settings:
    """Файлу немає або його зламано — звичайні налаштування: через них програма не має не відкритися."""
    path = folder / NAME
    if not path.exists():
        return Settings()
    try:
        return FILE.validate_json(path.read_bytes())
    except (OSError, ValueError):
        logger.warning("Налаштування не прочитано, беремо звичайні: %s", path, exc_info=True)
        return Settings()


def write_settings(folder: Path, settings: Settings) -> None:
    """Кидає OSError. Звичайні адреси сервісів не пишемо: закриється сервіс — нова версія матиме вже іншу адресу."""
    hidden = {"services"} if settings.services == Services() else None
    write_whole(folder / NAME, FILE.dump_json(settings, indent=2, exclude=hidden) + b"\n")
