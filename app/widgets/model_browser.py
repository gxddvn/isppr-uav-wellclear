from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget

from app import texts
from core.objects import UAV, Cylinder, Obstacle, Sphere


class ModelBrowser(QWidget):
    """Панель для вибору / додавання моделей у сцену."""

    # Сигнал, який передає вибрану модель або None
    selection_changed = pyqtSignal(object)

    def __init__(self, scene3d, parent=None):
        super().__init__(parent)
        self.scene3d = scene3d

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(texts.MODEL_LIST))
        self.list = QListWidget()
        layout.addWidget(self.list)

        row1 = QHBoxLayout()
        self.btn_add_uav = QPushButton(texts.ADD_UAV)
        self.btn_add_uav.setToolTip(texts.ADD_UAV_HINT)
        self.btn_add_plane = QPushButton(texts.ADD_PLANE)
        row1.addWidget(self.btn_add_uav)
        row1.addWidget(self.btn_add_plane)

        row2 = QHBoxLayout()
        self.btn_add_cylinder = QPushButton(texts.ADD_CYLINDER)
        self.btn_add_sphere = QPushButton(texts.ADD_SPHERE)
        row2.addWidget(self.btn_add_cylinder)
        row2.addWidget(self.btn_add_sphere)

        layout.addLayout(row1)
        layout.addLayout(row2)

        self.btn_delete = QPushButton(texts.DELETE_MODEL)
        self.btn_delete.setObjectName("delete")  # за цим ім'ям style.qss робить її червоною
        self.btn_delete.setToolTip(texts.DELETE_MODEL_HINT)
        layout.addWidget(self.btn_delete)

        layout.addStretch()

        # --- Події ---
        self.list.currentTextChanged.connect(self.on_model_selected)
        self.btn_add_uav.clicked.connect(lambda: self.add_model(UAV.kind))
        self.btn_add_plane.clicked.connect(lambda: self.add_model(Obstacle.kind))
        self.btn_add_cylinder.clicked.connect(lambda: self.add_model(Cylinder.kind))
        self.btn_add_sphere.clicked.connect(lambda: self.add_model(Sphere.kind))
        self.btn_delete.clicked.connect(self.delete_selected_model)

        # Ініціалізуємо список на старті
        self.editable = True
        self.refresh_list()
        self._update_buttons()

    def refresh_list(self):
        """Оновити список моделей з поточної сцени."""
        self.list.blockSignals(True)
        self.list.clear()
        for obj in self.scene3d.objects:
            self.list.addItem(obj.name)
        self.list.blockSignals(False)

    def show_new_scene(self):
        """На сцені тепер інші об'єкти: показати їх і вибрати перший."""
        self.refresh_list()
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.on_model_selected("")

    def set_editable(self, editable: bool):
        """Під час польоту моделі можна лише вибирати."""
        self.editable = editable
        self._update_buttons()

    def _update_buttons(self):
        for button in (self.btn_add_uav, self.btn_add_plane, self.btn_add_cylinder, self.btn_add_sphere):
            button.setEnabled(self.editable)
        can_delete = self.editable and self.list.currentItem() is not None
        self.btn_delete.setEnabled(can_delete)

    def select(self, model):
        """Вибирає модель, на яку натиснули на сцені. None — знімає вибір."""
        names = [obj.name for obj in self.scene3d.objects]
        self.list.setCurrentRow(names.index(model.name) if model else -1)

    def on_model_selected(self, name):
        """Коли користувач вибрав модель у списку."""
        self._update_buttons()
        if not name:
            self.scene3d.select_model(None)
            # Передаємо None, якщо нічого не вибрано
            self.selection_changed.emit(None)
            return

        for obj in self.scene3d.objects:
            if obj.name == name:
                self.scene3d.select_model(obj)
                # Еміт сигнал вибраної моделі
                self.selection_changed.emit(obj)
                return

        QMessageBox.warning(self, texts.ERROR, texts.MODEL_NOT_FOUND.format(name=name))
        self.selection_changed.emit(None)

    def add_model(self, kind: str):
        """Додає нову модель до сцени."""
        model = self.scene3d.add_model(kind)
        if model:
            self.refresh_list()

            # Знайти елемент за текстом
            items = self.list.findItems(model.name, Qt.MatchFlag.MatchExactly)
            if items:
                self.list.setCurrentItem(items[0])
                # Вибрали й емітимо сигнал
                self.selection_changed.emit(model)
        return model

    def delete_selected_model(self):
        """Видаляє поточно вибрану модель зі сцени."""
        selected_name = self.list.currentItem().text() if self.list.currentItem() else None
        if not selected_name:
            QMessageBox.warning(self, texts.ERROR, texts.NO_MODEL_SELECTED)
            return

        for obj in self.scene3d.objects:
            if obj.name == selected_name:
                self.scene3d.objects.remove(obj)
                if self.scene3d.selected == obj:
                    self.scene3d.selected = None
                self.scene3d.update()
                break

        # Оновлення списку й сигнал
        self.refresh_list()
        self._update_buttons()
        self.selection_changed.emit(None)
