"""Радник: які маневри можливі, чим кожен скінчиться і який обрати."""

from omyn.core.advisor.advice import Advice, Option, advise, can_wait
from omyn.core.advisor.candidates import candidates, within_limits
from omyn.core.advisor.criteria import Criterion
from omyn.core.advisor.futures import Futures
from omyn.core.advisor.right_of_way import Rule, rule_for

__all__ = [
    "Advice",
    "Criterion",
    "Futures",
    "Option",
    "Rule",
    "advise",
    "can_wait",
    "candidates",
    "rule_for",
    "within_limits",
]
