from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import texts
from app.errors import FILE_ERRORS, describe
from core import config
from core.kyiv_map import KyivMap

from .number_field import NumberField, ProblemLabel


class DistrictHeightsPanel(QWidget):
    heights_updated = pyqtSignal()

    def __init__(self, kyiv_map: KyivMap, parent=None):
        super().__init__(parent)
        self.kyiv = kyiv_map
        self.init_ui()
        self.reload_table()

    def init_ui(self):
        layout = QVBoxLayout(self)
        hint = QLabel(texts.MIN_ALTITUDES_HINT.format(margin=config.MIN_ALTITUDE_MARGIN))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels([texts.DISTRICT, texts.MIN_ALTITUDE])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide()  # номери рядків нічого не кажуть, а назвам районів бракує місця
        layout.addWidget(self.table)
        self.problem = ProblemLabel()
        layout.addWidget(self.problem)

        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton(texts.EXPORT_HEIGHTS)
        self.load_btn = QPushButton(texts.IMPORT_HEIGHTS)
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.load_btn)
        layout.addLayout(btn_layout)

        self.save_btn.clicked.connect(self.on_export)
        self.load_btn.clicked.connect(self.on_import)

    def reload_table(self):
        districts = self.kyiv.districts
        self.table.setRowCount(len(districts))
        for i, d in enumerate(districts):
            name_item = QTableWidgetItem(d.name)
            name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(i, 0, name_item)

            field = NumberField(config.HIGHEST_DISTRICT, texts.METRES)
            field.show_value(d.min_altitude)
            field.valueChanged.connect(self._make_on_value_changed(i))
            field.problem.connect(lambda problem, name=d.name: self._show_problem(name, problem))
            self.table.setCellWidget(i, 1, field)
        self.problem.show_problem("")

    def _show_problem(self, district: str, problem: str):
        self.problem.show_problem(texts.DISTRICT_PROBLEM.format(district=district, problem=problem) if problem else "")

    def apply_changes(self):
        """Застосовує введене, навіть якщо з поля ще не вийшли."""
        for row in range(self.table.rowCount()):
            self.table.cellWidget(row, 1).interpretText()

    def _make_on_value_changed(self, row):
        def handler(val):
            name = self.table.item(row, 0).text()
            self.kyiv.set_min_altitude(name, val)
            self.heights_updated.emit()

        return handler

    def on_export(self):
        self.apply_changes()
        path, _ = QFileDialog.getSaveFileName(self, texts.EXPORT_DIALOG_TITLE, "", texts.JSON_FILTER)
        if path:
            try:
                self.kyiv.export_min_altitudes(path)
                QMessageBox.information(self, texts.EXPORT_TITLE, texts.EXPORT_DONE)
            except OSError as e:
                QMessageBox.warning(self, texts.ERROR, describe(texts.EXPORT_FAILED, e))

    def on_import(self):
        path, _ = QFileDialog.getOpenFileName(self, texts.IMPORT_DIALOG_TITLE, "", texts.JSON_FILTER)
        if path:
            try:
                self.kyiv.import_min_altitudes(path)
            except FILE_ERRORS as e:
                QMessageBox.warning(self, texts.ERROR, describe(texts.IMPORT_FAILED, e))
                return
            self.reload_table()
            self.heights_updated.emit()
            QMessageBox.information(self, texts.IMPORT_TITLE, texts.IMPORT_DONE)
