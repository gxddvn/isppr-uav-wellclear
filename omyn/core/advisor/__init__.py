"""Радник: які маневри можливі, чим кожен скінчиться і який обрати."""

from omyn.core.advisor.advice import Advice, Option, advise, can_wait
from omyn.core.advisor.candidates import candidates, within_limits
from omyn.core.advisor.criteria import Criterion
from omyn.core.advisor.futures import Futures

__all__ = ["Advice", "Criterion", "Futures", "Option", "advise", "can_wait", "candidates", "within_limits"]
