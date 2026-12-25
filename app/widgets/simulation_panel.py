from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from app import texts
from app.scene3d.scene3d import State
from core import config
from core.flight import Control


class SimulationPanel(QWidget):
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    speed_changed = pyqtSignal(float)
    control_changed = pyqtSignal(Control)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(texts.SIMULATION))

        self.btn_start = QPushButton(texts.START)
        self.btn_pause = QPushButton(texts.PAUSE)
        self.btn_stop = QPushButton(texts.STOP)
        layout.addWidget(self.btn_start)
        layout.addWidget(self.btn_pause)
        layout.addWidget(self.btn_stop)

        self.speed_label = QLabel()
        self.speed_label.setWordWrap(True)
        layout.addWidget(self.speed_label)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(5)
        layout.addWidget(self.speed_slider)

        control_label = QLabel(texts.CONTROL)
        control_label.setWordWrap(True)
        layout.addWidget(control_label)
        self.control = QComboBox()
        self.control.addItems([texts.CONTROL_MODES[mode] for mode in Control])
        hint = texts.CONTROL_HINT.format(answer=config.ANSWER_S, in_danger=config.ANSWER_IN_DANGER_S)
        self.control.setToolTip(hint)
        layout.addWidget(self.control)
        layout.addStretch()

        self.btn_start.clicked.connect(lambda: self.start_clicked.emit())
        self.btn_pause.clicked.connect(lambda: self.pause_clicked.emit())
        self.btn_stop.clicked.connect(lambda: self.stop_clicked.emit())
        self.speed_slider.valueChanged.connect(self._on_slider)
        self.control.currentIndexChanged.connect(lambda index: self.control_changed.emit(list(Control)[index]))

        self._show_speed_label()
        self.show_state(State.STOPPED)

    def show_state(self, state: State):
        """Натиснути можна лише те, що зараз щось змінить."""
        self.btn_start.setEnabled(state in (State.STOPPED, State.PAUSED))
        self.btn_pause.setEnabled(state in (State.RUNNING, State.WAITING))
        self.btn_stop.setEnabled(state != State.STOPPED)

    def _on_slider(self):
        self._show_speed_label()
        self.speed_changed.emit(self._speed_factor())

    def _speed_factor(self) -> float:
        return self.speed_slider.value() / 5.0

    def _show_speed_label(self):
        self.speed_label.setText(texts.SIMULATION_SPEED.format(factor=self._speed_factor()))

    def show_speed(self, speed_factor: float):
        """Ставить повзунок на швидкість із файлу. Швидкість поза його межами стає крайньою."""
        with QSignalBlocker(self.speed_slider):
            self.speed_slider.setValue(round(speed_factor * 5))
        self._show_speed_label()
        shown = self._speed_factor()
        if shown != speed_factor:
            self.speed_changed.emit(shown)

    def show_control(self, control: Control):
        """Ставить перемикач на режим із файлу."""
        with QSignalBlocker(self.control):
            self.control.setCurrentIndex(list(Control).index(control))
