import math

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app import texts
from core import config
from core.flight import Advice, UavStep
from core.maneuvers import Maneuver, Option


class AdvicePanel(QWidget):
    """
    Порада маневру поруч зі сценою. Політ на відповідь не чекає, тому це панель, а не вікно.
    Якщо порад кілька, показує одну: спершу з червоної зони, а далі ту, що вже на екрані.
    """

    chosen = pyqtSignal(str, Maneuver)  # ім'я БПЛА й маневр, який обрав оператор

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advice: Advice | None = None
        self._decisions: dict[str, str] = {}  # ім'я БПЛА → його останнє рішення, найновіше в кінці
        self._answered: set[str] = set()  # для них оператор уже обрав, а крок, який це виконає, ще попереду
        self.lock = QTimer(self, singleShot=True, interval=round(config.ADVICE_LOCK_S * 1000))
        self.lock.timeout.connect(self._enable_buttons)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.last_decision, self.title, self.advised, self.countdown, self.also_waiting = labels = [
            QLabel() for _ in range(5)
        ]
        for label in labels:
            label.setWordWrap(True)
            layout.addWidget(label)

        # кнопки завжди на тих самих місцях: порада міняється в польоті, і під курсором не має опинитися інший маневр
        self.buttons = {}
        grid = QGridLayout()
        for place, maneuver in enumerate((Maneuver.LEFT, Maneuver.RIGHT, Maneuver.CLIMB, Maneuver.DESCEND)):
            button = self.buttons[maneuver] = QPushButton()
            button.clicked.connect(lambda _, chosen=maneuver: self._choose(chosen))
            grid.addWidget(button, place // 2, place % 2)
        layout.addLayout(grid)
        self.clear()

    def clear(self):
        self._decisions.clear()
        self._answered.clear()
        self._show_decisions()
        self.show_advice([])

    def show_advice(self, waiting: list[Advice]):
        """Поради, на які оператор ще не відповів."""
        before, self.advice = self.advice, self._most_urgent(waiting)
        advice = self.advice
        if before and advice and before.uav is not advice.uav:
            self.lock.start()
        for widget in (self.title, self.advised, *self.buttons.values()):
            widget.setVisible(advice is not None)
        others = [other.uav.name for other in waiting if other is not advice]
        self.also_waiting.setVisible(bool(others))
        self.countdown.setVisible(advice is not None and advice.act_in_s is not None)
        if advice is None:
            return

        zone = texts.DANGER_ZONE if advice.risk >= config.DANGER_RISK else texts.WARNING_ZONE
        self.title.setText(zone.format(name=advice.uav.name))
        best = advice.options[0]
        self.advised.setText(texts.ADVICE.format(maneuver=texts.MANEUVERS[best.maneuver], closest=best.closest))
        if advice.act_in_s is not None:
            self.countdown.setText(texts.PROGRAM_ACTS_IN.format(seconds=math.ceil(advice.act_in_s)))
        self.also_waiting.setText(texts.ALSO_WAITING.format(names=", ".join(others)))

        options = {option.maneuver: option for option in advice.options}
        for maneuver, button in self.buttons.items():
            name, option = texts.MANEUVERS[maneuver], options.get(maneuver)
            if option:
                button.setText(texts.MANEUVER_OPTION.format(name=name, closest=option.closest, risk=option.risk))
            else:
                button.setText(texts.MANEUVER_IMPOSSIBLE.format(name=name))
        self._enable_buttons()

    def _enable_buttons(self):
        possible = {option.maneuver for option in self.advice.options} if self.advice else set()
        for maneuver, button in self.buttons.items():
            button.setEnabled(maneuver in possible and not self.lock.isActive())

    def _most_urgent(self, waiting: list[Advice]) -> Advice | None:
        in_danger = [advice for advice in waiting if advice.risk >= config.DANGER_RISK]
        candidates = in_danger or waiting
        shown = self.advice.uav.name if self.advice else ""
        return next((advice for advice in candidates if advice.uav.name == shown), next(iter(candidates), None))

    def show_decisions(self, steps: list[UavStep]):
        """Останнє рішення лишається на екрані: інакше не видно, чому БПЛА повернув."""
        for name in self._answered:  # відповідь могла й не знадобитися: загроза саме минула
            self._decisions.pop(name, None)
        self._answered.clear()
        for step in steps:
            if step.by_program:
                self._add_decision(texts.CHOSEN_BY_PROGRAM, step.uav.name, step.by_program.option)
            elif step.by_operator:
                self._add_decision(texts.CHOSEN_BY_OPERATOR, step.uav.name, step.by_operator)
        self._show_decisions()

    def _add_decision(self, text: str, name: str, option: Option):
        self._decisions.pop(name, None)
        self._decisions[name] = text.format(
            name=name, maneuver=texts.MANEUVERS[option.maneuver], closest=option.closest
        )

    def _show_decisions(self):
        self.last_decision.setText("\n".join(list(self._decisions.values())[-config.DECISIONS_SHOWN :]))
        self.last_decision.setVisible(bool(self._decisions))

    def _choose(self, maneuver: Maneuver):
        assert self.advice is not None  # без поради кнопок не видно
        # на паузі маневр почнеться лише після «Старту», а побачити свій вибір треба одразу
        option = next(option for option in self.advice.options if option.maneuver == maneuver)
        self._add_decision(texts.CHOSEN_BY_OPERATOR, self.advice.uav.name, option)
        self._answered.add(self.advice.uav.name)
        self._show_decisions()
        self.chosen.emit(self.advice.uav.name, maneuver)
