import math

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app import texts
from core import config
from core.flight import Advice, UavStep
from core.maneuvers import Maneuver, Option
from core.risk_model import Level, Threat


class AdvicePanel(QWidget):
    """
    Рівень тривоги, від кого загроза й порада маневру — поруч зі сценою.
    Політ на відповідь не чекає, тому це панель, а не вікно.
    Якщо порад кілька, показує одну: спершу з червоної зони, а далі ту, що вже на екрані.
    """

    chosen = pyqtSignal(str, Maneuver)  # ім'я БПЛА й маневр, який обрав оператор

    def __init__(self, parent=None):
        super().__init__(parent)
        self.advice: Advice | None = None
        self._waiting: set[str] = set()  # імена БПЛА, про які ще треба відповісти
        self._decisions: dict[str, str] = {}  # ім'я БПЛА → його останнє рішення, найновіше в кінці
        self._answered: set[str] = set()  # для них оператор уже обрав, а крок, який це виконає, ще попереду
        self.lock = QTimer(self, singleShot=True, interval=round(config.ADVICE_LOCK_S * 1000))
        self.lock.timeout.connect(self._enable_buttons)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.level, self.threat, self.also_in_alarm = (QLabel() for _ in range(3))
        self.level.setProperty("level", str(Level.SAFE))  # без цього Qt не врахує відступи зі style.qss
        self.last_decision, self.advised, self.countdown, self.also_waiting = (QLabel() for _ in range(4))
        self._told: tuple | None = None  # про кого зараз написано в threat
        self._told_steps = 0  # скільки кроків тому
        for label in (
            self.level,
            self.threat,
            self.also_in_alarm,
            self.last_decision,
            self.advised,
            self.countdown,
            self.also_waiting,
        ):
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
        self.show_level([])

    def show_level(self, steps: list[UavStep]):
        """Рівень тривоги. Коли є порада, то саме для її БПЛА: кнопки під написом керують ним."""
        for label in (self.level, self.threat, self.also_in_alarm):
            label.setVisible(bool(steps))
        if not steps:
            self._told = None
            return
        advised = self.advice.uav.name if self.advice else ""
        step = max(steps, key=lambda step: (step.uav.name == advised, step.risk))
        self.level.setText(texts.LEVELS[step.level].format(name=step.uav.name))
        if self.level.property("level") != step.level:
            self.level.setProperty("level", str(step.level))
            self.level.style().polish(self.level)  # інакше колір із style.qss лишиться старим

        # хто чекає на відповідь, названий нижче, у also_waiting
        others = [
            other.uav.name
            for other in steps
            if other is not step and other.level != Level.SAFE and other.uav.name not in self._waiting
        ]
        self.also_in_alarm.setText(texts.ALSO_IN_ALARM.format(names=", ".join(others)))
        self.also_in_alarm.setVisible(bool(others))

        threat = min(step.threats, key=lambda threat: (-threat.risk, threat.distance), default=None)
        about = step.uav.name, step.level, threat and threat.other.name
        self._told_steps += 1
        # числа міняються щокроку, і прочитати їх можна, лише якщо оновлювати рідше
        if about != self._told or self._told_steps >= round(config.ADVICE_REFRESH_S / config.STEP_S):
            self._told, self._told_steps = about, 0
            self.threat.setText(self._describe(threat) if threat else texts.NOBODY_AROUND)

    @staticmethod
    def _describe(threat: Threat) -> str:
        text = texts.THREAT if threat.closest_in else texts.THREAT_STAYS
        seconds = max(threat.closest_in, 1)  # «через 0 с» нічого не каже
        return text.format(who=threat.other.name, distance=threat.distance, seconds=seconds, closest=threat.closest)

    def show_advice(self, waiting: list[Advice]):
        """Поради, на які оператор ще не відповів."""
        before, self.advice = self.advice, self._most_urgent(waiting)
        self._waiting = {advice.uav.name for advice in waiting}
        advice = self.advice
        if before and advice and before.uav is not advice.uav:
            self.lock.start()
        for widget in (self.advised, *self.buttons.values()):
            widget.setVisible(advice is not None)
        others = [other.uav.name for other in waiting if other is not advice]
        self.also_waiting.setVisible(bool(others))
        self.countdown.setVisible(advice is not None and advice.act_in_s is not None)
        if advice is None:
            return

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
        """
        Останнє рішення лишається на екрані: інакше не видно, чому БПЛА повернув.
        Відстані тут немає: після маневру БПЛА повертається на маршрут, і число з поради вже хибне.
        """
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
        self._decisions[name] = text.format(name=name, maneuver=texts.MANEUVERS[option.maneuver])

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
