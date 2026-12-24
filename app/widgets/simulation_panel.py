from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from app import texts


class SimulationPanel(QWidget):
    start_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    speed_changed = pyqtSignal(float)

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

        layout.addWidget(QLabel(texts.SIMULATION_SPEED))
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(1, 10)
        self.speed_slider.setValue(5)
        layout.addWidget(self.speed_slider)
        layout.addStretch()

        self.btn_start.clicked.connect(lambda: self.start_clicked.emit())
        self.btn_pause.clicked.connect(lambda: self.pause_clicked.emit())
        self.btn_stop.clicked.connect(lambda: self.stop_clicked.emit())
        self.speed_slider.valueChanged.connect(lambda val: self.speed_changed.emit(val / 5.0))

    def show_speed(self, speed_factor: float):
        """Ставить повзунок на швидкість із файлу. Швидкість поза його межами стає крайньою."""
        with QSignalBlocker(self.speed_slider):
            self.speed_slider.setValue(round(speed_factor * 5))
        shown = self.speed_slider.value() / 5.0
        if shown != speed_factor:
            self.speed_changed.emit(shown)
