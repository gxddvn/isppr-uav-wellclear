import logging
import os

from PyQt6.QtWidgets import QFileDialog, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget

from app import texts
from app.errors import FILE_ERRORS, describe
from core.paths import TEMPLATES_DIR
from core.scenario import read_scenario, write_scenario

logger = logging.getLogger(__name__)


class TemplatesPanel(QWidget):
    """Панель керування шаблонами симуляцій."""

    def __init__(self, scene3d, parent=None):
        super().__init__(parent)
        self.scene3d = scene3d

        # 📁 Папка для збереження шаблонів за замовчуванням
        self.templates_dir = str(TEMPLATES_DIR)
        os.makedirs(self.templates_dir, exist_ok=True)

        # --- UI ---
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(texts.TEMPLATES))

        self.list = QListWidget()
        layout.addWidget(self.list)

        self.btn_load = QPushButton(texts.LOAD_TEMPLATE)
        self.btn_save = QPushButton(texts.SAVE_TEMPLATE)
        self.btn_refresh = QPushButton(texts.REFRESH_TEMPLATES)
        layout.addWidget(self.btn_save)
        layout.addWidget(self.btn_load)
        layout.addWidget(self.btn_refresh)
        layout.addStretch()

        # --- Події ---
        self.btn_save.clicked.connect(self.save_template)
        self.btn_load.clicked.connect(self.load_template_dialog)
        self.btn_refresh.clicked.connect(self.refresh_list)
        self.list.itemDoubleClicked.connect(self.load_selected_template)

        # --- Початкове завантаження ---
        self.refresh_list()

    # ---------------------------------------------------------
    # 📜 Оновлення списку шаблонів у директорії templates
    # ---------------------------------------------------------
    def refresh_list(self):
        self.list.clear()
        if not os.path.exists(self.templates_dir):
            os.makedirs(self.templates_dir)

        files = [f for f in os.listdir(self.templates_dir) if f.endswith(".json")]
        if not files:
            self.list.addItem(texts.NO_TEMPLATES)
            self.list.setEnabled(False)
        else:
            self.list.setEnabled(True)
            for f in sorted(files):
                self.list.addItem(f)
        logger.debug("Шаблонів у теці: %d", len(files))

    # ---------------------------------------------------------
    # 💾 Збереження шаблону
    # ---------------------------------------------------------
    def save_template(self):
        # 🔸 Пропонуємо користувачу вибрати шлях, але дефолтно відкриваємо templates/
        with self.scene3d.paused():
            path, _ = QFileDialog.getSaveFileName(
                self, texts.SAVE_TEMPLATE, os.path.join(self.templates_dir, "New_Template.json"), texts.TEMPLATE_FILTER
            )
        if not path:
            return

        try:
            flight = self.scene3d.flight
            write_scenario(path, flight.save(), flight.kyiv_map.min_altitudes(), flight.speed_factor)
            QMessageBox.information(self, texts.SUCCESS, texts.TEMPLATE_SAVED.format(path=path))
            self.refresh_list()
        except OSError as e:
            QMessageBox.critical(self, texts.ERROR, describe(texts.TEMPLATE_SAVE_FAILED, e))

    # ---------------------------------------------------------
    # 📂 Завантаження шаблону через діалог (вибір вручну)
    # ---------------------------------------------------------
    def load_template_dialog(self):
        with self.scene3d.paused():
            path, _ = QFileDialog.getOpenFileName(self, texts.LOAD_TEMPLATE, self.templates_dir, texts.TEMPLATE_FILTER)
            if path:
                self._load_template_from_path(path)

    # ---------------------------------------------------------
    # 📦 Завантаження шаблону при кліку на елемент списку
    # ---------------------------------------------------------
    def load_selected_template(self, item):
        filename = item.text()
        path = os.path.join(self.templates_dir, filename)
        with self.scene3d.paused():
            if not os.path.exists(path):
                QMessageBox.warning(self, texts.ERROR, texts.TEMPLATE_FILE_MISSING)
                return
            self._load_template_from_path(path)

    # ---------------------------------------------------------
    # 🧠 Реальне завантаження шаблону з JSON
    # ---------------------------------------------------------
    def _load_template_from_path(self, path):
        try:
            template = read_scenario(path)
            # висот і швидкості у старих шаблонах немає, тоді лишаються ті, що є
            self.scene3d.load_objects(template["objects"], template.get("min_altitudes"), template.get("speed_factor"))
            logger.info("Відкрито шаблон %s", path)
            QMessageBox.information(self, texts.DONE, texts.TEMPLATE_LOADED.format(name=os.path.basename(path)))
        except FILE_ERRORS as e:
            QMessageBox.critical(self, texts.ERROR, describe(texts.TEMPLATE_LOAD_FAILED, e))
