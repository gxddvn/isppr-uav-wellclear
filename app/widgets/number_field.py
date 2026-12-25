import math

from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtGui import QValidator
from PyQt6.QtWidgets import QDoubleSpinBox, QLabel

from app import texts


class NumberField(QDoubleSpinBox):
    """
    Число від нуля до highest. Кома й крапка рівноцінні.

    Недопустиме видно одразу: воно червоне, а problem каже словами, що не так. Коли з поля виходять,
    у ньому знову попереднє число, тож на екрані завжди те, що справді на сцені.
    """

    problem = pyqtSignal(str)  # порожньо — все гаразд

    def __init__(self, highest: float, unit: str, parent=None):
        super().__init__(parent)
        self.highest, self.unit = highest, unit
        self.setRange(0, highest)
        self.setDecimals(2)
        self.setKeyboardTracking(False)  # «120» — одна зміна, а не 1, 12 і 120
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.lineEdit().textEdited.connect(self._on_typed)

    def show_value(self, value: float):
        """Показує число зі сцени, навіть якщо у файлі воно за межами поля. valueChanged при цьому мовчить."""
        with QSignalBlocker(self):
            self.setRange(min(0.0, value), max(self.highest, value))
            self.setValue(value)
        self._tell("", wrong=False)

    def wheelEvent(self, event):
        # інакше, прокручуючи таблицю, непомітно міняєш числа під курсором
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    # --- як Qt читає й пише текст ---
    def textFromValue(self, value: float) -> str:
        return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")

    def valueFromText(self, text: str) -> float:
        number = self._read(text)
        return self.value() if number is None else number

    def validate(self, text: str, position: int):
        fits = self._read(text) is not None
        return (QValidator.State.Acceptable if fits else QValidator.State.Intermediate), text, position

    def fixup(self, text: str) -> str:
        """Qt кличе це, коли з поля виходять, а в ньому недопустиме. Далі він сам повертає попереднє число."""
        kept = self.textFromValue(self.value())
        self._tell(f"{self._allowed()} {texts.NUMBER_KEPT.format(number=kept)}", wrong=False)
        return text

    def _read(self, text: str) -> float | None:
        if text == self.textFromValue(self.value()):  # нічого не введено; у файлі могло бути й число поза межами
            return self.value()
        try:
            number = float("".join(text.split()).replace(",", "."))
        except ValueError:
            return None
        return number if math.isfinite(number) and 0 <= number <= self.highest else None

    def _on_typed(self, text: str):
        wrong = self._read(text) is None
        self._tell(self._allowed() if wrong else "", wrong)

    def _allowed(self) -> str:
        return texts.NUMBER_ALLOWED.format(highest=self.textFromValue(self.highest), unit=self.unit)

    def _tell(self, problem: str, wrong: bool):
        if self.property("wrong") != wrong:
            self.setProperty("wrong", wrong)
            self.style().polish(self)
        self.problem.emit(problem)


class ProblemLabel(QLabel):
    """Напис під полями: що не так із введеним. Коли все гаразд, його не видно."""

    def __init__(self, *fields: NumberField):
        super().__init__()
        self.setObjectName("problem")
        self.setWordWrap(True)
        self.hide()
        for field in fields:
            field.problem.connect(self.show_problem)

    def show_problem(self, problem: str):
        self.setText(problem)
        self.setVisible(bool(problem))
