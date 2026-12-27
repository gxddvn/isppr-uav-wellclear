"""
Відкрити програму одразу з готовим сценарієм, щоб не йти щоразу в меню.

    uv run python tests/demo.py crossing        сценарії: head_on, overtaking, crossing, dense, tower
    uv run python tests/demo.py dense --act     одразу в режимі «маневрує сама»
"""

import argparse
import sys
from pathlib import Path

from omyn.contract import OpenDemo
from omyn.core.world import Control, Scenario
from omyn.data.cities import Cities
from omyn.data.demos import Demo
from omyn.desktop import log
from omyn.desktop.desk import Desk
from omyn.desktop.main import create_application, program_folder
from omyn.desktop.page_build import build_if_needed
from omyn.desktop.window import Window
from omyn.session import Session
from omyn.session.commands import SetControl


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("name", choices=[demo.value for demo in Demo])
    options.add_argument("--act", action="store_true", help="програма маневрує сама")
    chosen = options.parse_args()
    log.configure()
    build_if_needed()
    application = create_application()
    cities = Cities(Path("немає"))  # лише Київ, який іде разом із програмою
    desk = Desk(Session(Scenario()), cities, program_folder())
    desk.execute(OpenDemo(Demo(chosen.name)))
    if chosen.act:
        desk.session.execute(SetControl(Control.ACT))
    window = Window(desk)
    window.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
