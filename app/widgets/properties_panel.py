from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QFormLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app import texts
from core import config

from .number_field import NumberField, ProblemLabel


class PropertiesPanel(QWidget):
    """Редактор параметрів вибраної моделі з двостороннім зв'язуванням."""

    model_updated = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_model = None
        self._shown: dict[str, float | None] = {}  # що з моделі зараз у полях

        self.layout = QVBoxLayout(self)
        self.label_model = QLabel(texts.SELECTED_MODEL.format(name=texts.NOTHING_SELECTED))
        self.layout.addWidget(self.label_model)

        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)  # на Mac поля інакше вузькі
        self.edit_speed = NumberField(config.HIGHEST_SPEED, texts.KMH)
        self.edit_altitude = NumberField(config.HIGHEST_ALTITUDE, texts.METRES)
        self.fields = {"speed": self.edit_speed, "altitude": self.edit_altitude}
        self.problems = {name: ProblemLabel(field) for name, field in self.fields.items()}
        for name, title in (("speed", texts.SPEED), ("altitude", texts.ALTITUDE)):
            self.form.addRow(title, self.fields[name])
            self.form.addRow(self.problems[name])
            self.fields[name].valueChanged.connect(lambda value, name=name: self._change(name, value))
        self.layout.addLayout(self.form)

        self.btn_apply = QPushButton(texts.APPLY)
        self.layout.addWidget(self.btn_apply)
        self.layout.addStretch()
        self.btn_apply.clicked.connect(self.apply_changes)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(200)  # мілісекунди
        self._poll_timer.timeout.connect(self._poll_model)
        self._poll_timer.start()

        self.set_model(None)

    def set_model(self, model):
        """Підключення нової моделі до редактора."""
        self.apply_changes()  # щойно введене стосується попередньої
        self.current_model = model
        name = model.name if model else texts.NOTHING_SELECTED
        self.label_model.setText(texts.SELECTED_MODEL.format(name=name))
        for attribute, field in self.fields.items():
            field.setEnabled(model is not None)
            if model:
                field.show_value(getattr(model, attribute))
            else:
                field.show_value(0.0)
                field.clear()
            self._shown[attribute] = getattr(model, attribute, None)

    def apply_changes(self):
        """Застосовує введене, навіть якщо з поля ще не вийшли."""
        for field in self.fields.values():
            if field.isEnabled():
                field.interpretText()

    def _change(self, attribute: str, value: float):
        if self.current_model and self.isEnabled():  # панель вимкнено, доки триває політ
            setattr(self.current_model, attribute, value)
            self._shown[attribute] = value
            self.model_updated.emit(self.current_model)

    def _poll_model(self):
        """Опитування моделі — оновлюємо поля, якщо модель змінилася зовні."""
        if self.current_model is None or any(field.hasFocus() for field in self.fields.values()):
            return
        for attribute, field in self.fields.items():
            value = getattr(self.current_model, attribute)
            if value != self._shown[attribute]:
                field.show_value(value)
                self._shown[attribute] = value
