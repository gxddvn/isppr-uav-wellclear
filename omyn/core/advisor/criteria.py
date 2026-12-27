"""
Критерії вибору за неповної інформації: ми знаємо, що зробимо самі, але не знаємо, що зробить інший.

Рядок таблиці — маневр, стовпчик — що зроблять інші. У клітинці виграш: більше — безпечніше.
"""

from enum import StrEnum

import numpy as np

from omyn.core import config
from omyn.core.motion.legs import Numbers


class Criterion(StrEnum):
    WALD = "wald"  # найкращий із найгірших випадків
    SAVAGE = "savage"  # найменший жаль: скільки втратимо проти найкращого маневру для того самого випадку
    HURWICZ = "hurwicz"  # між найгіршим і найкращим випадком
    LAPLACE = "laplace"  # усі випадки однаково ймовірні


def wald(table: Numbers) -> Numbers:
    worst: Numbers = table.min(axis=1)
    return worst


def savage(table: Numbers) -> Numbers:
    """Жаль перевернуто: 1 — жаліти нема за чим."""
    regret = (table.max(axis=0) - table).max(axis=1)
    kept: Numbers = 1 - regret
    return kept


def hurwicz(table: Numbers, pessimism: float) -> Numbers:
    mixed: Numbers = pessimism * table.min(axis=1) + (1 - pessimism) * table.max(axis=1)
    return mixed


def laplace(table: Numbers) -> Numbers:
    average: Numbers = table.mean(axis=1)
    return average


def judge(table: Numbers, risk: float, safe: float) -> tuple[Criterion, Numbers]:
    """
    Критерій для такого ризику й оцінка кожного рядка.

    safe — виграш, з якого порушення немає. Коли від найгіршого випадку не рятує жоден маневр, Вальд порівнював би
    самі лише поразки й забував про випадки, де врятуватися можна. Тоді беремо Севіджа.
    """
    if risk > config.CAUTIOUS_RISK:
        worst = wald(table)
        if worst.max() >= safe:
            return Criterion.WALD, worst
        return Criterion.SAVAGE, savage(table)
    if risk > config.CALM_RISK:
        return Criterion.HURWICZ, hurwicz(table, float(np.clip(risk, *config.PESSIMISM)))
    return Criterion.LAPLACE, laplace(table)
