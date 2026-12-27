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

from omyn.core import config

Numbers = NDArray[np.float64]


@dataclass(frozen=True, eq=False, slots=True)
class Relative:
    """Де інший відносно нашого в кожну мить прогнозу. Рядок — пара, стовпчик — мить."""

    times: Numbers
    x: Numbers
    y: Numbers
    z: Numbers


@dataclass(frozen=True, eq=False, slots=True)
class Approach:
    """
    Найближче зближення кожної пари. Якщо зона порушиться, то під час першого порушення: пізніше маршрути можуть
    звести тих самих двох ще раз.
    """

    enters: Numbers  # коли інший опиниться в зоні; якщо ніколи — нескінченність
    time: Numbers  # коли буде найближче
    horizontal: Numbers  # метри по карті
    vertical: Numbers  # метри по висоті, плюс — інший вище
    zones: Numbers  # відстань у зонах, те саме q
    exposure: Numbers  # наскільки це близько й скоро, див. exposure()


def approach(where: Relative, radius: Numbers, height: Numbers) -> Approach:
    start, change = _scaled(where, radius, height)
    lengths = np.diff(where.times)
    s, squared = _nearest(start, change)
    moments = where.times[:-1] + s * lengths

    begin, inside = _inside(start, change)
    first, met = np.argmax(inside, axis=-1), inside.any(axis=-1)
    number = np.arange(inside.shape[-1])
    after = number >= first[..., None]
    this_time = after & (np.cumsum(~inside & after, axis=-1) == 0)
    nearest = np.argmin(np.where(this_time | ~met[..., None], squared, np.inf), axis=-1)

    def at(values: Numbers) -> Numbers:
        taken: Numbers = np.take_along_axis(values, nearest[..., None], -1)[..., 0]
        return taken

    def between(values: Numbers) -> Numbers:
        return at(values[..., :-1] + s * np.diff(values))

    return Approach(
        enters=_first(where.times, begin, first, met),
        time=at(moments),
        horizontal=np.hypot(between(where.x), between(where.y)),
        vertical=between(where.z),
        zones=np.sqrt(at(squared)),
        exposure=exposure(moments, np.sqrt(squared)),
    )


def nearness(where: Relative, radius: Numbers, height: Numbers) -> Numbers:
    """Лише найменша відстань у зонах: коли пар тисячі, решта зайва."""
    zones: Numbers = np.sqrt(_nearest(*_scaled(where, radius, height))[1].min(axis=-1))
    return zones


def violates(where: Relative, radius: Numbers, height: Numbers) -> NDArray[np.bool_]:
    """Чи опиниться інший у зоні хоч колись за прогноз."""
    violated: NDArray[np.bool_] = _inside(*_scaled(where, radius, height))[1].any(axis=-1)
    return violated


def entry(where: Relative, radius: Numbers, height: Numbers) -> Numbers:
    """Коли інший уперше опиниться в зоні. Якщо вже там — перша мить прогнозу, якщо ніколи — нескінченність."""
    begin, inside = _inside(*_scaled(where, radius, height))
    return _first(where.times, begin, np.argmax(inside, axis=-1), inside.any(axis=-1))


def exposure(moments: Numbers, zones: Numbers) -> Numbers:
    """
    Найбільше за весь прогноз (1 − t/T) / (1 + q²): t — коли це буде, T — довжина прогнозу, q — відстань у зонах.
    Удар зараз — 1, на межі Well Clear зараз — 0,5, а те, що аж у кінці прогнозу, важить нуль.
    """
    worst: Numbers = (np.clip(1 - moments / config.FORECAST_S, 0, 1) / (1 + zones**2)).max(axis=-1)
    return worst


Axes = tuple[Numbers, Numbers, Numbers]


def _nearest(start: Axes, change: Axes) -> tuple[Numbers, Numbers]:
    """Найближча точка кожного проміжку: у якій його частці й квадрат відстані там."""
    (ax, ay, az), (bx, by, bz) = start, change
    speed = bx * bx + by * by + bz * bz
    with np.errstate(divide="ignore", invalid="ignore"):  # летять поруч, відстань не міняється
        s = np.where(speed > 0, np.clip(-(ax * bx + ay * by + az * bz) / speed, 0, 1), 0)
    return s, (ax + s * bx) ** 2 + (ay + s * by) ** 2 + (az + s * bz) ** 2


def _inside(start: Axes, change: Axes) -> tuple[Numbers, NDArray[np.bool_]]:
    """Для кожного проміжку: з якої його частки інший у зоні й чи він там узагалі буває."""
    (ax, ay, az), (bx, by, bz) = start, change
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
    return begin, inside


def _first(times: Numbers, begin: Numbers, interval: NDArray[np.int64], met: NDArray[np.bool_]) -> Numbers:
    s = np.take_along_axis(begin, interval[..., None], -1)[..., 0]
    entered: Numbers = np.where(met, times[interval] + s * np.diff(times)[interval], np.inf)
    return entered


def _scaled(where: Relative, radius: Numbers, height: Numbers) -> tuple[Axes, Axes]:
    """Відносне місце в зонах: на початку кожного проміжку й на скільки воно за проміжок зміниться."""
    radius, height = np.asarray(radius)[..., None], np.asarray(height)[..., None]
    x, y, z = where.x / radius, where.y / radius, where.z / height
    return (x[..., :-1], y[..., :-1], z[..., :-1]), (np.diff(x), np.diff(y), np.diff(z))
