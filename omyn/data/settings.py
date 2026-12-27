"""Налаштування програми: файл settings.json у її теці. Поки що тут лише адреси сервісів."""

import logging
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from omyn.data.cities import Services

logger = logging.getLogger(__name__)

NAME = "settings.json"


@dataclass(frozen=True, slots=True)
class Settings:
    services: Services = Services()


FILE: TypeAdapter[Settings] = TypeAdapter(Settings)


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
