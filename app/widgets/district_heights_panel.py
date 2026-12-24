from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app import texts
from app.errors import FILE_ERRORS, describe


class DistrictHeightsPanel(QWidget):
    heights_updated = pyqtSignal(dict)

    def __init__(self, kyiv_map_layer, parent=None):
        super().__init__(parent)
        self.kyiv = kyiv_map_layer
        self.init_ui()
        self.reload_table()

    def init_ui(self):
        layout = QVBoxLayout(self)
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels([texts.DISTRICT, texts.MIN_ALTITUDE])
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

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
            name_item = QTableWidgetItem(d["name"])
            name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(i, 0, name_item)

            spin = QSpinBox()
            spin.setRange(0, 5000)
            spin.setValue(int(d.get("min_altitude", 0)))
            spin.valueChanged.connect(self._make_on_value_changed(i))
            self.table.setCellWidget(i, 1, spin)

    def _make_on_value_changed(self, row):
        def handler(val):
            name = self.table.item(row, 0).text()
            self.kyiv.set_min_altitude_for_district_by_name(name, float(val))
            mapping = {d["name"]: d["min_altitude"] for d in self.kyiv.districts}
            self.heights_updated.emit(mapping)

        return handler

    def on_export(self):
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
            mapping = {d["name"]: d["min_altitude"] for d in self.kyiv.districts}
            self.heights_updated.emit(mapping)
            QMessageBox.information(self, texts.IMPORT_TITLE, texts.IMPORT_DONE)
