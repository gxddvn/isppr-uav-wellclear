"""
Де й коли двоє зблизяться найбільше і коли увійдуть у зону.

Рух між сусідніми митями прогнозу вважаємо рівномірним, тому відносне місце на проміжку — пряма: d(s) = a + s·b,
де s від 0 до 1. Міряємо в безпечних відстанях: по карті в радіусах зони R, по висоті в її висотах H.

    найближче    q²(s) = |a + s·b|²  найменше при  s = −(a·b)/(b·b), але не поза проміжком.
                 q — на скільки зон розійшлися: 610 м по карті й 76 м по висоті однаково важливі.
    вхід у зону  по карті   |a + s·b|² = 1 — квадратне рівняння, між його коренями апарат у крузі;
                 по висоті  |z + s·c| < 1 — теж проміжок. Де обидва перетнулися, там апарат усередині циліндра.

Похибка від випрямлення дуг: дрон, який повертає 40° за секунду на 27 м/с, за пів секунди відхиляється від прямої
на 0,6 м.
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Numbers = NDArray[np.float64]


@dataclass(frozen=True, eq=False, slots=True)
class Relative:
    """Де інший відносно нашого в кожну мить прогнозу. Рядок — пара, стовпчик — мить."""

    times: Numbers
    x: Numbers
    y: Numbers
    z: Numbers


@dataclass(frozen=True, eq=False, slots=True)
class Closest:
    """Найближче зближення кожної пари."""

    time: Numbers
    horizontal: Numbers  # метри по карті
    vertical: Numbers  # метри по висоті, плюс — інший вище
    zones: Numbers  # відстань у зонах, те саме q


def closest(where: Relative, radius: Numbers, height: Numbers) -> Closest:
    x, y, z = where.x, where.y, where.z
    ax, ay, az = _scaled(where, radius, height)
    bx, by, bz = (np.diff(a, axis=-1) for a in (ax, ay, az))
    ax, ay, az = ax[..., :-1], ay[..., :-1], az[..., :-1]
    speed = bx * bx + by * by + bz * bz
    with np.errstate(divide="ignore", invalid="ignore"):  # летять поруч, відстань не міняється
        s = np.where(speed > 0, np.clip(-(ax * bx + ay * by + az * bz) / speed, 0, 1), 0)
    squared = (ax + s * bx) ** 2 + (ay + s * by) ** 2 + (az + s * bz) ** 2
    nearest = np.argmin(squared, axis=-1, keepdims=True)
    s = np.take_along_axis(s, nearest, -1)

    def at(values: Numbers) -> Numbers:
        before = np.take_along_axis(values, nearest, -1)
        between: Numbers = (before + s * (np.take_along_axis(values, nearest + 1, -1) - before))[..., 0]
        return between

    return Closest(
        time=at(np.broadcast_to(where.times, x.shape)),
        horizontal=np.hypot(at(x), at(y)),
        vertical=at(z),
        zones=np.sqrt(np.take_along_axis(squared, nearest, -1)[..., 0]),
    )


def entry(where: Relative, radius: Numbers, height: Numbers) -> Numbers:
    """Коли інший уперше опиниться в зоні. Якщо вже там — перша мить прогнозу, якщо ніколи — нескінченність."""
    ax, ay, az = _scaled(where, radius, height)
    bx, by, bz = (np.diff(a, axis=-1) for a in (ax, ay, az))
    ax, ay, az = ax[..., :-1], ay[..., :-1], az[..., :-1]
    a, b, c = bx * bx + by * by, ax * bx + ay * by, ax * ax + ay * ay - 1
    with np.errstate(divide="ignore", invalid="ignore"):
        root = np.sqrt(b * b - a * c)  # NaN: пряма повз круг
        in_circle = np.where(a > 1e-12, (-b - root) / a, np.where(c < 0, -np.inf, np.nan))
        out_circle = np.where(a > 1e-12, (-b + root) / a, np.inf)
        first, second = (-1 - az) / bz, (1 - az) / bz
        level = np.abs(bz) < 1e-12
        in_layer = np.where(level, np.where(np.abs(az) < 1, -np.inf, np.nan), np.minimum(first, second))
        out_layer = np.where(level, np.inf, np.maximum(first, second))
        begin = np.maximum(np.maximum(in_circle, in_layer), 0)
        inside = begin < np.minimum(np.minimum(out_circle, out_layer), 1)  # з NaN порівняння завжди хибне
    interval = np.argmax(inside, axis=-1)
    s = np.take_along_axis(begin, interval[..., None], -1)[..., 0]
    time = where.times[interval] + s * np.diff(where.times)[interval]
    entered: Numbers = np.where(inside.any(axis=-1), time, np.inf)
    return entered


def _scaled(where: Relative, radius: Numbers, height: Numbers) -> tuple[Numbers, Numbers, Numbers]:
    radius, height = np.asarray(radius)[..., None], np.asarray(height)[..., None]
    return where.x / radius, where.y / radius, where.z / height
