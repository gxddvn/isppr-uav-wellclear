import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app import texts
from app.errors import describe, install_excepthook
from app.logs import ConsoleHandler
from app.logs import configure as configure_logging
from app.scene3d.scene3d import MODEL_CLASSES, Scene3D
from app.scene_files import load_scene_files
from app.widgets.console_panel import ConsolePanel
from app.widgets.district_heights_panel import DistrictHeightsPanel
from app.widgets.model_browser import ModelBrowser
from app.widgets.properties_panel import PropertiesPanel
from app.widgets.simulation_panel import SimulationPanel
from app.widgets.templates_panel import TemplatesPanel
from core.flight import Flight
from core.paths import STYLE_PATH
from ml.ml_system import LOAD_ERRORS, MLSystem

logger = logging.getLogger("app.main")  # не __name__: під час запуску це «__main__»


class MainWindow(QMainWindow):
    def __init__(self, ml_system=None):
        super().__init__()
        self.setWindowTitle(texts.APP_TITLE)
        self.resize(1280, 720)

        self._create_menu()

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(2)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter, stretch=10)

        self.console = ConsolePanel()
        main_layout.addWidget(self.console, stretch=2)
        log_handler = ConsoleHandler(self.console.log)
        log_handler.attach()
        self.console.destroyed.connect(lambda: log_handler.detach())

        self.load_errors = []
        self.ml_system = ml_system or self._load_ml_system()

        files = load_scene_files()
        self.flight = Flight(files.kyiv_map, self.ml_system, MODEL_CLASSES)
        self.scene3d = Scene3D(self.flight, files, parent=self)
        splitter.addWidget(self.scene3d)

        left_tabs = QTabWidget()
        self.model_browser = ModelBrowser(self.scene3d)
        self.properties_panel = PropertiesPanel()
        self.templates_panel = TemplatesPanel(scene3d=self.scene3d)
        self.district_heights_panel = DistrictHeightsPanel(self.flight.kyiv_map)
        left_tabs.addTab(self.district_heights_panel, texts.TAB_DISTRICT_HEIGHTS)
        left_tabs.addTab(self.model_browser, texts.TAB_MODELS)
        left_tabs.addTab(self.properties_panel, texts.TAB_PROPERTIES)
        left_tabs.addTab(self.templates_panel, texts.TAB_TEMPLATES)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(left_tabs)
        self.locked_hint = QLabel(texts.EDITING_LOCKED)
        self.locked_hint.setWordWrap(True)
        self.locked_hint.hide()
        side_layout.addWidget(self.locked_hint)
        splitter.addWidget(side)
        self.scene3d.model_browser = self.model_browser

        self.district_heights_panel.heights_updated.connect(self.scene3d.update)
        self.scene3d.scene_replaced.connect(self.district_heights_panel.reload_table)
        self.model_browser.selection_changed.connect(self.properties_panel.set_model)
        self.properties_panel.model_updated.connect(self.on_model_updated)
        self.scene3d.editing_allowed.connect(self.set_editable)

        self.sim_panel = SimulationPanel()
        splitter.addWidget(self.sim_panel)

        splitter.setSizes([250, 900, 250])

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(texts.STATUS_READY)
        self.model_browser.refresh_list()
        self.sim_panel.start_clicked.connect(lambda: self.status_bar.showMessage(texts.STATUS_STARTED))
        self.sim_panel.pause_clicked.connect(lambda: self.status_bar.showMessage(texts.STATUS_PAUSED))
        self.sim_panel.stop_clicked.connect(lambda: self.status_bar.showMessage(texts.STATUS_STOPPED))

        # на Mac кнопка не забирає фокус, тож щойно введене в поля ще не застосовано
        self.sim_panel.start_clicked.connect(self.properties_panel.apply_changes)
        self.sim_panel.start_clicked.connect(self.scene3d.start_simulation)
        self.sim_panel.pause_clicked.connect(self.scene3d.pause_simulation)
        self.sim_panel.stop_clicked.connect(self.scene3d.stop_simulation)

        self.sim_panel.speed_changed.connect(self.on_speed_changed)
        self.scene3d.scene_replaced.connect(lambda: self.sim_panel.show_speed(self.flight.speed_factor))

        self.load_errors += self.scene3d.load_errors
        if self.load_errors:
            # вікно ще не показано, тому повідомлення відкриваємо після старту
            QTimer.singleShot(0, self.show_load_errors)

    def _load_ml_system(self):
        try:
            return MLSystem()
        except LOAD_ERRORS as e:
            self.load_errors.append(describe(texts.NETWORK_FAILED, e))
            return None

    def show_load_errors(self):
        QMessageBox.warning(self, texts.LOAD_FAILED_TITLE, "\n\n".join(self.load_errors))

    def set_editable(self, editable: bool):
        """Правити сцену можна лише до «Старту» й після «Стопу»."""
        self.model_browser.set_editable(editable)
        self.properties_panel.setEnabled(editable)
        self.district_heights_panel.setEnabled(editable)
        self.locked_hint.setVisible(not editable)

    def on_speed_changed(self, speed_factor: float):
        self.scene3d.set_speed_factor(speed_factor)
        logger.info("Швидкість ×%.1f", speed_factor)

    def on_model_updated(self, model):
        model.position[1] = model.altitude
        self.scene3d.update()

    def _create_menu(self):
        menubar = QMenuBar()
        self.setMenuBar(menubar)

        file_menu = menubar.addMenu(texts.MENU_FILE)

        action_new = file_menu.addAction(texts.MENU_NEW_PROJECT)
        file_menu.addSeparator()
        action_exit = file_menu.addAction(texts.MENU_EXIT)

        action_new.triggered.connect(self.new_project)
        action_exit.triggered.connect(self.close)

        view_menu = menubar.addMenu(texts.MENU_VIEW)

        toggle_console_action = view_menu.addAction(texts.MENU_TOGGLE_CONSOLE)
        toggle_console_action.setCheckable(True)
        toggle_console_action.setChecked(True)
        toggle_console_action.triggered.connect(self.toggle_console)

        help_menu = menubar.addMenu(texts.MENU_HELP)

        about_action = help_menu.addAction(texts.MENU_ABOUT)
        about_action.triggered.connect(self.show_about)

    def new_project(self):
        with self.scene3d.paused():
            confirm = QMessageBox.question(
                self,
                texts.MENU_NEW_PROJECT,
                texts.NEW_PROJECT_QUESTION,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm == QMessageBox.StandardButton.Yes:
                self.scene3d.load_objects([])
                logger.info("Створено новий порожній проєкт")
                self.status_bar.showMessage(texts.STATUS_NEW_PROJECT)

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, texts.OPEN_PROJECT_TITLE, "", texts.JSON_OR_ANY_FILTER)
        if path:
            logger.info("Відкрито файл: %s", path)
            self.status_bar.showMessage(texts.STATUS_OPENED.format(path=path))

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(self, texts.SAVE_PROJECT_TITLE, "", texts.JSON_FILTER)
        if path:
            logger.info("Збережено проєкт: %s", path)
            self.status_bar.showMessage(texts.STATUS_SAVED)

    def toggle_console(self, visible: bool):
        self.console.setVisible(visible)
        self.status_bar.showMessage(texts.STATUS_CONSOLE_SHOWN if visible else texts.STATUS_CONSOLE_HIDDEN)

    def show_about(self):
        QMessageBox.information(self, texts.MENU_ABOUT, texts.ABOUT)


if __name__ == "__main__":
    configure_logging()
    install_excepthook()

    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE_PATH.read_text(encoding="utf-8"))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
