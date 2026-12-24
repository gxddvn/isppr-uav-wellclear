import json
import logging
import os
from datetime import datetime

from PyQt6.QtWidgets import QFileDialog, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget

from app import texts
from app.errors import FILE_ERRORS, describe
from core.paths import TEMPLATES_DIR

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
        path, _ = QFileDialog.getSaveFileName(
            self, texts.SAVE_TEMPLATE, os.path.join(self.templates_dir, "New_Template.json"), texts.TEMPLATE_FILTER
        )
        if not path:
            return

        scene_objects = self.scene3d.get_objects_data()
        template = {"name": os.path.basename(path), "created_at": datetime.now().isoformat(), "objects": scene_objects}

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(template, f, indent=4, ensure_ascii=False)
            QMessageBox.information(self, texts.SUCCESS, texts.TEMPLATE_SAVED.format(path=path))
            self.refresh_list()
        except OSError as e:
            QMessageBox.critical(self, texts.ERROR, describe(texts.TEMPLATE_SAVE_FAILED, e))

    # ---------------------------------------------------------
    # 📂 Завантаження шаблону через діалог (вибір вручну)
    # ---------------------------------------------------------
    def load_template_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, texts.LOAD_TEMPLATE, self.templates_dir, texts.TEMPLATE_FILTER)
        if not path:
            return
        self._load_template_from_path(path)

    # ---------------------------------------------------------
    # 📦 Завантаження шаблону при кліку на елемент списку
    # ---------------------------------------------------------
    def load_selected_template(self, item):
        filename = item.text()
        path = os.path.join(self.templates_dir, filename)
        if not os.path.exists(path):
            QMessageBox.warning(self, texts.ERROR, texts.TEMPLATE_FILE_MISSING)
            return
        self._load_template_from_path(path)

    # ---------------------------------------------------------
    # 🧠 Реальне завантаження шаблону з JSON
    # ---------------------------------------------------------
    def _load_template_from_path(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                template = json.load(f)

            self.scene3d.load_objects_from_template(template["objects"])
            QMessageBox.information(self, texts.DONE, texts.TEMPLATE_LOADED.format(name=template["name"]))
            logger.info("Відкрито шаблон %s", path)
        except FILE_ERRORS as e:
            QMessageBox.critical(self, texts.ERROR, describe(texts.TEMPLATE_LOAD_FAILED, e))
