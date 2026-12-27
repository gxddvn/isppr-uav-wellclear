"""
Відкрити програму з готовим сценарієм. Меню зі сценаріями додасть UW-REL-001.

    uv run python tests/demo.py crossing        сценарії: head_on, overtaking, crossing, dense, tower
    uv run python tests/demo.py dense --act     одразу в режимі «маневрує сама»
"""

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from scenarios import DEMOS

from omyn.core.world import NO_DISTRICTS, Control, Districts
from omyn.data import KYIV
from omyn.data.cities import Cities
from omyn.desktop import log
from omyn.desktop.desk import Desk
from omyn.desktop.main import create_application, program_folder
from omyn.desktop.page_build import build_if_needed
from omyn.desktop.window import Window
from omyn.session import Session


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("name", choices=list(DEMOS))
    options.add_argument("--act", action="store_true", help="програма маневрує сама")
    chosen = options.parse_args()
    log.configure()
    build_if_needed()
    application = create_application()
    cities = Cities(Path("немає"))  # лише Київ, який іде разом із програмою
    kyiv = cities.find(KYIV.id)
    scenario = replace(DEMOS[chosen.name], control=Control.ACT if chosen.act else Control.ADVISE)
    districts = Districts(kyiv.info.districts) if kyiv else NO_DISTRICTS
    session = Session(replace(scenario, city=kyiv.info.city if kyiv else KYIV), districts)
    window = Window(Desk(session, cities, program_folder()))
    window.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
