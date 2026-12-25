"""Логіка не залежить від вікна: core працює там, де немає ні PyQt, ні OpenGL."""

import subprocess
import sys

import pytest

from core.paths import ROOT

UI_LIBRARIES = "('PyQt6', 'OpenGL', 'trimesh')"


@pytest.mark.parametrize(
    "module", ["core.flight", "core.kyiv_map", "core.maneuvers", "core.objects", "core.risk_model", "core.scenario"]
)
def test_core_does_not_import_app(module):
    code = f"import sys, {module}; assert not [m for m in sys.modules if m == 'app' or m.startswith('app.')]"
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_program_loads_neither_pytorch_nor_the_map_generator():
    """З PyTorch вікно відкривалося б на пів секунди довше, а карту качає з інтернету лише окрема команда."""
    code = """
import sys
from app.main import MainWindow, QApplication
application = QApplication([])
window = MainWindow()
assert not {"torch", "osmnx", "core.map_generator"} & set(sys.modules)
"""
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_logic_tests_run_without_ui_libraries():
    """Політ зі сценарію, коли PyQt і OpenGL імпортувати неможливо."""
    code = f"""
import sys
for name in {UI_LIBRARIES}:
    sys.modules[name] = None  # тепер import цієї бібліотеки — помилка
from tests.golden import load_scenarios, observe
name, scenario = next(iter(load_scenarios().items()))
assert observe(scenario) == scenario["now"]
"""
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)
