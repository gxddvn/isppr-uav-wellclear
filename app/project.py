"""
Сцена у файлі. Проєкти й шаблони записано однаково, тому відкриває їх, зберігає й помічає незбережене один код.
"""

from app.scene3d.scene3d import Scene3D
from core.flight import Control
from core.scenario import read_scenario, write_scenario


class Project:
    def __init__(self, scene3d: Scene3D) -> None:
        self.scene3d = scene3d
        self.flight = scene3d.flight
        self.mark_saved()

    def _contents(self) -> tuple:
        """Те, що шкода втратити. Швидкості програвання тут немає: питати через неї не варто."""
        return self.flight.save(), self.flight.kyiv_map.min_altitudes(), self.flight.control

    def mark_saved(self) -> None:
        """Відтепер зміни рахуються від того, що на сцені зараз."""
        self._saved = self._contents()

    @property
    def changed(self) -> bool:
        """Чи є на сцені щось, чого немає у файлі."""
        return self._contents() != self._saved

    def open(self, path: str) -> None:
        """Якщо файл зламано, кидає одну з FILE_ERRORS, а сцена лишається."""
        scenario = read_scenario(path)
        # висот і швидкості у старих файлах немає, тоді лишаються ті, що є. А режим тоді завжди «Лише радить»
        self.scene3d.load_objects(
            scenario["objects"],
            scenario.get("min_altitudes"),
            scenario.get("speed_factor"),
            scenario.get("control", Control.ADVISE),
        )
        self.mark_saved()

    def save(self, path: str) -> None:
        flight = self.flight
        write_scenario(path, flight.save(), flight.kyiv_map.min_altitudes(), flight.speed_factor, flight.control)
        self.mark_saved()

    def clear(self) -> None:
        self.scene3d.load_objects([])
        self.mark_saved()
