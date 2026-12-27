"""Чому міста немає і як про це сказати."""

from enum import StrEnum


class CityProblem(StrEnum):
    """Словами це пояснює сторінка."""

    NO_INTERNET = "no_internet"
    SERVICE_BUSY = "service_busy"  # забагато запитів або сервер перевантажено: спробувати за хвилину
    SERVICE_FAILED = "service_failed"  # відповів помилкою або чимось незрозумілим
    NOT_FOUND = "not_found"  # такого місця в OpenStreetMap немає
    TOO_LITTLE = "too_little"  # на карті там ні доріг, ні будинків
    TOO_BIG = "too_big"  # це вже область, а не місто
    CANNOT_WRITE = "cannot_write"


class CityError(Exception):
    """Місто не завантажено. Те, що вже лежало на диску, лишилося."""

    def __init__(self, problem: CityProblem, details: str = "") -> None:
        super().__init__(f"{problem}: {details}")
        self.problem = problem


class Cancelled(Exception):
    """Людина натиснула «Скасувати»."""
