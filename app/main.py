import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt6.QtCore import QLibraryInfo, Qt, QTimer, QTranslator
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
from app.errors import FILE_ERRORS, describe, install_excepthook
from app.logs import ConsoleHandler
from app.logs import configure as configure_logging
from app.project import Project
from app.scene3d.scene3d import MODEL_CLASSES, Scene3D, State
from app.scene_files import load_scene_files
from app.widgets.advice_panel import AdvicePanel
from app.widgets.console_panel import ConsolePanel
from app.widgets.district_heights_panel import DistrictHeightsPanel
from app.widgets.model_browser import ModelBrowser
from app.widgets.properties_panel import PropertiesPanel
from app.widgets.simulation_panel import SimulationPanel
from app.widgets.templates_panel import TemplatesPanel
from core import config
from core.flight import Control, Flight, UavStep
from core.paths import DEMO_PATH, STYLE_PATH

logger = logging.getLogger("app.main")  # не __name__: під час запуску це «__main__»


class MainWindow(QMainWindow):
    def __init__(self, ml_system=None):
        super().__init__()
        self.setWindowTitle(texts.APP_TITLE)
        self.resize(*config.WINDOW_SIZE)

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
        self.project = Project(self.scene3d)
        self.project_path = ""  # файл проєкту на сцені; порожньо, доки його не відкрили й не зберегли

        left_tabs = QTabWidget()
        self.model_browser = ModelBrowser(self.scene3d)
        self.properties_panel = PropertiesPanel()
        self.templates_panel = TemplatesPanel(self.project, self.may_replace_scene, self.apply_typed)
        self.district_heights_panel = DistrictHeightsPanel(self.flight.kyiv_map)
        left_tabs.addTab(self.district_heights_panel, texts.TAB_DISTRICT_HEIGHTS)
        left_tabs.addTab(self.model_browser, texts.TAB_MODELS)
        left_tabs.addTab(self.properties_panel, texts.TAB_PROPERTIES)
        left_tabs.addTab(self.templates_panel, texts.TAB_TEMPLATES)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(left_tabs, stretch=1)
        self.advice_panel = AdvicePanel()
        side_layout.addWidget(self.advice_panel)
        self.locked_hint = QLabel(texts.EDITING_LOCKED)
        self.locked_hint.setWordWrap(True)
        self.locked_hint.hide()
        side_layout.addWidget(self.locked_hint)
        splitter.addWidget(side)
        self.scene3d.model_browser = self.model_browser
        self.scene3d.picked.connect(self.model_browser.select)

        self.district_heights_panel.heights_updated.connect(self.scene3d.update)
        self.scene3d.scene_replaced.connect(self.district_heights_panel.reload_table)
        self.scene3d.scene_replaced.connect(self.forget_project_file)
        self.model_browser.selection_changed.connect(self.properties_panel.set_model)
        self.properties_panel.model_updated.connect(self.on_model_updated)
        self.scene3d.state_changed.connect(self.show_state)
        self.scene3d.stepped.connect(self.on_step)
        self.advice_panel.chosen.connect(self.scene3d.answer)

        self.sim_panel = SimulationPanel()
        splitter.addWidget(self.sim_panel)

        splitter.setStretchFactor(0, 1)  # коли вікно ширшає, все додаткове місце дістається сцені
        splitter.setSizes([config.WINDOW_SIZE[0], 320, 160])

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.state_label = QLabel(texts.STATES[self.scene3d.state])
        self.status_bar.addPermanentWidget(self.state_label)  # тимчасові повідомлення його не закривають

        # на Mac кнопка не забирає фокус, тож щойно введене в поля ще не застосовано
        self.sim_panel.start_clicked.connect(self.apply_typed)
        self.sim_panel.start_clicked.connect(self.scene3d.start_simulation)
        self.sim_panel.pause_clicked.connect(self.scene3d.pause_simulation)
        self.sim_panel.stop_clicked.connect(self.scene3d.stop_simulation)

        self.sim_panel.speed_changed.connect(self.on_speed_changed)
        self.scene3d.scene_replaced.connect(lambda: self.sim_panel.show_speed(self.flight.speed_factor))
        self.sim_panel.control_changed.connect(self.on_control_changed)
        self.scene3d.scene_replaced.connect(lambda: self.sim_panel.show_control(self.flight.control))

        self.load_errors += self.scene3d.load_errors
        self._open_demo()
        if self.load_errors:
            # вікно ще не показано, тому повідомлення відкриваємо після старту
            QTimer.singleShot(0, self.show_load_errors)

    def _load_ml_system(self):
        if not config.NETWORK_ENABLED:
            return None
        from ml.ml_system import LOAD_ERRORS, MLSystem  # тут, а не вгорі: PyTorch вантажиться пів секунди

        try:
            return MLSystem()
        except LOAD_ERRORS as e:
            self.load_errors.append(describe(texts.NETWORK_FAILED, e))
            return None

    def _open_demo(self):
        """Програма відкривається з готовою сценою: щоб побачити політ і тривогу, досить натиснути «Старт»."""
        try:
            self.project.open(str(DEMO_PATH))
        except FILE_ERRORS as e:
            self.load_errors.append(describe(texts.DEMO_FAILED, e))

    def show_load_errors(self):
        QMessageBox.warning(self, texts.LOAD_FAILED_TITLE, "\n\n".join(self.load_errors))

    def show_state(self, state: State):
        """Стан польоту знає сцена, а кнопки, рядок стану й панелі лише показують його."""
        self.state_label.setText(texts.STATES[state])
        self.sim_panel.show_state(state)
        self.set_editable(state == State.STOPPED)

    def say(self, text: str):
        """Коротке повідомлення в рядку стану. Згодом зникає: наступна дія могла вже все змінити."""
        self.status_bar.showMessage(text, round(config.MESSAGE_S * 1000))

    def set_editable(self, editable: bool):
        """Правити сцену можна лише до «Старту» й після «Стопу»."""
        self.model_browser.set_editable(editable)
        self.properties_panel.setEnabled(editable)
        if editable:  # у полях ще числа з польоту: показати ті, що повернув «Стоп»
            self.properties_panel.set_model(self.properties_panel.current_model)
            self.advice_panel.clear()
        self.district_heights_panel.setEnabled(editable)
        self.locked_hint.setVisible(not editable)

    def on_speed_changed(self, speed_factor: float):
        self.scene3d.set_speed_factor(speed_factor)
        logger.info("Швидкість ×%.1f", speed_factor)

    def on_control_changed(self, control: Control):
        self.flight.set_control(control)
        self.advice_panel.show_advice(list(self.flight.advice.values()))  # на паузі кроків немає, а відлік уже інший
        logger.info("%s %s", texts.CONTROL, texts.CONTROL_MODES[control])

    def on_step(self, steps: list[UavStep]):
        self.advice_panel.show_decisions(steps)
        self.advice_panel.show_advice(list(self.flight.advice.values()))
        self.advice_panel.show_level(steps)

    def on_model_updated(self, model):
        model.position[1] = model.altitude
        self.scene3d.update()

    def _create_menu(self):
        menubar = QMenuBar()
        self.setMenuBar(menubar)

        file_menu = menubar.addMenu(texts.MENU_FILE)

        action_new = file_menu.addAction(texts.MENU_NEW_PROJECT)
        action_open = file_menu.addAction(texts.MENU_OPEN_PROJECT)
        action_save = file_menu.addAction(texts.MENU_SAVE_PROJECT)
        file_menu.addSeparator()
        action_exit = file_menu.addAction(texts.MENU_EXIT)

        action_new.triggered.connect(self.new_project)
        action_open.triggered.connect(self.open_project)
        action_save.triggered.connect(self.save_project)
        action_exit.triggered.connect(self.close)

        view_menu = menubar.addMenu(texts.MENU_VIEW)

        toggle_console_action = view_menu.addAction(texts.MENU_TOGGLE_CONSOLE)
        toggle_console_action.setCheckable(True)
        toggle_console_action.setChecked(True)
        toggle_console_action.triggered.connect(self.toggle_console)

        help_menu = menubar.addMenu(texts.MENU_HELP)

        about_action = help_menu.addAction(texts.MENU_ABOUT)
        about_action.triggered.connect(self.show_about)

    def apply_typed(self):
        """Застосовує все, що введено в поля."""
        self.properties_panel.apply_changes()
        self.district_heights_panel.apply_changes()

    # --- проєкт ---
    def may_replace_scene(self) -> bool:
        """Питає, що робити з незбереженими змінами. False — користувач передумав, сцену не чіпаємо."""
        self.apply_typed()  # введене в поля теж зміна, навіть якщо «Застосувати» не натиснуто
        if not self.project.changed:
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self, texts.UNSAVED_TITLE, texts.UNSAVED_QUESTION, buttons.Save | buttons.Discard | buttons.Cancel
        )
        if answer == buttons.Save:
            return self.save_project()
        return answer == buttons.Discard

    def new_project(self):
        with self.scene3d.paused():
            if self.may_replace_scene():
                self.project.clear()
                logger.info("Створено новий порожній проєкт")
                self.say(texts.STATUS_NEW_PROJECT)

    def open_project(self):
        with self.scene3d.paused():
            if not self.may_replace_scene():
                return
            path, _ = QFileDialog.getOpenFileName(
                self, texts.OPEN_PROJECT_TITLE, self.project_path, texts.JSON_OR_ANY_FILTER
            )
            if not path:
                return
            try:
                self.project.open(path)
            except FILE_ERRORS as e:
                QMessageBox.critical(self, texts.ERROR, describe(texts.PROJECT_LOAD_FAILED, e))
                return
        self.project_path = path
        logger.info("Відкрито проєкт %s", path)
        self.say(texts.STATUS_OPENED.format(path=path))

    def save_project(self) -> bool:
        """False — проєкт не збережено: користувач передумав або файл не записався."""
        self.apply_typed()
        with self.scene3d.paused():
            path, _ = QFileDialog.getSaveFileName(
                self, texts.SAVE_PROJECT_TITLE, self.project_path or texts.PROJECT_FILE, texts.JSON_FILTER
            )
            if not path:
                return False
            try:
                self.project.save(path)
            except OSError as e:
                QMessageBox.critical(self, texts.ERROR, describe(texts.PROJECT_SAVE_FAILED, e))
                return False
        self.project_path = path
        logger.info("Збережено проєкт %s", path)
        self.say(texts.STATUS_SAVED)
        return True

    def forget_project_file(self):
        """На сцені вже інше: «Зберегти» не має пропонувати файл попереднього проєкту."""
        self.project_path = ""

    def closeEvent(self, event):
        with self.scene3d.paused():
            if self.may_replace_scene():
                self.scene3d.stop_simulation()  # щоб політ не тривав у закритому вікні
                event.accept()
            else:
                event.ignore()

    def toggle_console(self, visible: bool):
        self.console.setVisible(visible)
        self.say(texts.STATUS_CONSOLE_SHOWN if visible else texts.STATUS_CONSOLE_HIDDEN)

    def show_about(self):
        QMessageBox.information(self, texts.MENU_ABOUT, texts.ABOUT)


def prepare_app(app: QApplication):
    """Спільне для всіх вікон: тема й українські кнопки в готових вікнах Qt, як-от «Зберегти» і «Скасувати»."""
    # Свій стиль у кожної системи малює віджети по-різному, а світла система лишала б білі поля на темному вікні.
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyleSheet(STYLE_PATH.read_text(encoding="utf-8"))
    translator = QTranslator(app)
    if translator.load("qtbase_uk", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    else:
        logger.warning("Немає українського перекладу Qt: частина кнопок буде англійською")


if __name__ == "__main__":
    configure_logging()
    install_excepthook()

    app = QApplication(sys.argv)
    prepare_app(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
