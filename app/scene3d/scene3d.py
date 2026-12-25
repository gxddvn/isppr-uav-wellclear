import logging
from contextlib import contextmanager
from enum import StrEnum

from OpenGL.GL import (
    GL_AMBIENT,
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_COLOR_MATERIAL,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_DIFFUSE,
    GL_LIGHT0,
    GL_LIGHT_MODEL_TWO_SIDE,
    GL_LIGHTING,
    GL_NORMALIZE,
    GL_ONE,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_POSITION,
    GL_SMOOTH,
    GL_SRC_ALPHA,
    GL_TRUE,
    glBlendFuncSeparate,
    glClear,
    glClearColor,
    glEnable,
    glLightfv,
    glLightModeli,
    glShadeModel,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtWidgets import QMessageBox

from app import texts
from app.scene_files import SceneFiles
from core import config
from core.flight import Control, Flight
from core.maneuvers import Maneuver, Option
from core.objects import UAV
from core.risk_model import Level

from .camera import apply_camera, set_projection
from .draw_utils import create_display_list
from .mouse_events import SceneMouseHandler
from .obstacle import PlaneModel
from .static_obstacle import CylinderModel, SphereModel
from .uav import UAVModel

logger = logging.getLogger(__name__)


SUN = (0.4, 1.0, -0.7, 0.0)  # звідки світить: згори, з південного заходу; 0 наприкінці — світло звідусіль однакове

MODEL_CLASSES = {cls.kind: cls for cls in (UAVModel, PlaneModel, CylinderModel, SphereModel)}


class State(StrEnum):
    """Що зараз із польотом. Лише з цього малюються кнопки, рядок стану й заборона правити сцену."""

    STOPPED = "stopped"
    RUNNING = "running"
    WAITING = "waiting"  # летить, і є порада, на яку оператор ще не відповів
    PAUSED = "paused"


class Scene3D(QOpenGLWidget, SceneMouseHandler):
    """
    Малює політ і передає йому дії користувача. Усі розрахунки — в core/flight.py.

    Від «Старту» до «Стопу», на паузі теж, сцену не правлять: інакше «Стоп» не знав би, що повертати.
    Новий проєкт і шаблон спершу закінчують політ.
    """

    state_changed = pyqtSignal(State)
    scene_replaced = pyqtSignal()  # на сцені все нове: об'єкти, висоти районів, швидкість програвання, режим
    stepped = pyqtSignal(list)  # зроблено крок; список UavStep
    picked = pyqtSignal(object)  # натиснули на об'єкт, а None — повз усі

    def __init__(self, flight: Flight, files: SceneFiles, parent=None):
        super().__init__(parent)
        self.setMinimumSize(800, 600)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)  # щоб помітити, що кнопку відпустили, коли сцена цього не чула

        self.flight = flight
        self.kyiv_map = files.kyiv_map
        self.meshes = files.meshes
        self.load_errors = files.errors

        # Камера
        self.camera_distance = config.CAMERA_DISTANCE
        self.camera_yaw = config.CAMERA_YAW
        self.camera_pitch = config.CAMERA_PITCH
        self.held_target = None  # поки модель перетягують, камера дивиться сюди

        self.selected = None
        self.display_lists: dict[str, int] = {}  # тип об'єкта → його 3D-модель, підготовлена для відеокарти

        # --- Симуляція ---
        self.is_simulating = False
        self.levels: dict[str, Level] = {}  # ім'я БПЛА → рівень тривоги на останньому кроці
        self._told_state = State.STOPPED  # про цей стан решта вікна вже знає
        self._answers: dict[str, Maneuver] = {}  # ім'я БПЛА → маневр, який щойно обрав оператор
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.update_simulation_step)

    @property
    def objects(self):
        return self.flight.objects

    @property
    def camera_target(self):
        """Камера тримає в центрі БПЛА: на карті всього міста апарат завбільшки 10 м не видно."""
        if self.held_target:
            return self.held_target
        focus = self.flight.uav or next(iter(self.objects), None)
        return (focus.position[0], focus.altitude, focus.position[2]) if focus else (0.0, 0.0, 0.0)

    @property
    def enlarge(self) -> float:
        """У скільки разів збільшено апарати, щоб їх було видно здалеку."""
        return max(1.0, self.camera_distance / config.CAMERA_DISTANCE)

    def initializeGL(self):
        glClearColor(0.1, 0.1, 0.12, 1.0)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_NORMALIZE)
        glEnable(GL_COLOR_MATERIAL)
        glShadeModel(GL_SMOOTH)

        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glLightfv(GL_LIGHT0, GL_DIFFUSE, [0.7, 0.7, 0.7, 1.0])
        glLightfv(GL_LIGHT0, GL_AMBIENT, [0.2, 0.2, 0.2, 1.0])
        glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, GL_TRUE)  # деталі моделей пласкі, їх видно з обох боків

        glEnable(GL_BLEND)
        # Друга пара — для прозорості самої картинки: вона лишається повністю непрозорою.
        # Інакше вікно ще раз змішує сцену зі своїм тлом, і світлі кольори стають зовсім іншими.
        glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE_MINUS_SRC_ALPHA)

        self.kyiv_map.load_texture_qt()
        self.display_lists.clear()  # підготовлене для попереднього з'єднання з відеокартою вже не існує

    def _display_list(self, kind: str):
        """Модель готуємо, коли її вперше малюємо: лише тоді вікно вже має справу з відеокартою."""
        if kind in self.meshes and kind not in self.display_lists:
            self.display_lists[kind] = create_display_list(self.meshes[kind])
        return self.display_lists.get(kind)

    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        set_projection(self.width(), self.height(), self.camera_distance)
        apply_camera(self)
        glLightfv(GL_LIGHT0, GL_POSITION, SUN)  # після камери: сонце стоїть на місці, коли її повертають

        self.kyiv_map.draw()

        enlarge = self.enlarge
        for obj in self.objects:
            obj.display_list = self._display_list(obj.kind)
            obj.draw(enlarge)

        # --- Траєкторії для UAV та Obstacle ---
        for obj in self.objects:
            obj.draw_trajectory(enlarge)

        # --- Райони й зони навколо БПЛА: напівпрозорі, тому після всього, що видно крізь них ---
        self.kyiv_map.draw_min_altitude_boxes()
        for obj in self.objects:
            obj.draw_surroundings(self.levels.get(obj.name))

        if self.selected:
            self.selected.draw_outline(enlarge)

    def add_model(self, kind: str):
        """Новий об'єкт з'являється там, куди дивиться камера, інакше на карті міста його не знайти."""
        x, _, z = self.camera_target
        model = self.flight.add(kind)
        model.position[0], model.position[2] = x, z
        self.update()
        return model

    def load_objects(self, objects, min_altitudes=None, speed_factor=None, control=Control.ADVISE):
        """
        Замінює сцену на записану у файлі, і політ на цьому закінчується.
        Якщо файл зламано, кидає помилку: сцена лишається, політ триває.
        """
        self.flight.load(objects, min_altitudes, speed_factor, control)
        self._end_simulation()
        self.selected = None
        self.update()

        if hasattr(self, "model_browser") and self.model_browser:
            self.model_browser.show_new_scene()
        self.scene_replaced.emit()

    def select_model(self, obj):
        """Показує на сцені, що об'єкт вибрано. None — не вибрано жодного."""
        self.selected = obj
        self.update()

    @contextmanager
    def paused(self):
        """Поки відкрито вікно з питанням, політ чекає. Потім триває далі, якщо його за цей час не закінчили."""
        was_simulating = self.is_simulating
        if was_simulating:
            self.pause_simulation()
        try:
            yield
        finally:
            if was_simulating and self.flight.in_progress:
                self.resume_simulation()

    def start_simulation(self):
        """Починає політ або продовжує його після паузи."""
        if self.is_simulating:
            return
        problem = self.flight.prepare_start()
        if problem:
            text = texts.START_PROBLEMS[problem.reason].format(
                name=problem.name, altitude=problem.altitude, margin=config.MIN_ALTITUDE_MARGIN
            )
            QMessageBox.warning(self, texts.ERROR, text)
            return
        self._run()
        logger.info("Симуляцію запущено")

    @property
    def state(self) -> State:
        if not self.flight.in_progress:
            return State.STOPPED
        if not self.is_simulating:
            return State.PAUSED
        return State.WAITING if self.flight.advice else State.RUNNING

    def _tell_state(self):
        if self.state != self._told_state:
            self._told_state = self.state
            self.state_changed.emit(self.state)

    def _run(self):
        self.is_simulating = True
        self.timer.start(self._step_interval())
        self._tell_state()

    def _step_interval(self) -> int:
        """Скільки мілісекунд чекати між кроками. Сам крок завжди той самий, тому політ від цього не залежить."""
        return round(config.STEP_S * 1000 / self.flight.speed_factor)

    def set_speed_factor(self, speed_factor: float):
        self.flight.speed_factor = speed_factor
        if self.is_simulating:
            self.timer.setInterval(self._step_interval())

    def pause_simulation(self):
        if not self.is_simulating:
            return
        self.is_simulating = False
        self.timer.stop()
        self._tell_state()
        logger.info("Симуляцію призупинено")

    def resume_simulation(self):
        self._run()
        logger.info("Симуляцію продовжено")

    def stop_simulation(self):
        """Закінчує політ і повертає сцену, якою вона була на «Старті»."""
        if not self.flight.in_progress:
            return
        self.flight.reset()
        self._end_simulation()
        self.update()
        logger.info("Симуляцію зупинено")

    def _end_simulation(self):
        self._answers.clear()
        self.levels.clear()
        self.is_simulating = False
        self.timer.stop()
        self._tell_state()

    def update_simulation_step(self):
        try:
            steps = self.flight.step(self._operator_answer)
        except Exception:
            self.pause_simulation()  # інакше та сама помилка повторюватиметься кожні 50 мс
            raise
        self._answers.clear()  # відповідь стосується лише тієї поради, яку оператор бачив
        if not steps:
            logger.warning("На сцені немає БПЛА")
            self.pause_simulation()
            return
        for step in steps:
            if step.by_program:
                option, strategy = step.by_program.option, step.by_program.strategy
                logger.info(
                    "%s: маневр «%s» обрала програма: до висоти %.1f, %s",
                    step.uav.name,
                    texts.MANEUVERS[option.maneuver],
                    option.altitude,
                    strategy,
                )
        self.levels = {step.uav.name: step.level for step in steps}
        self.stepped.emit(steps)
        self._tell_state()
        self.update()

    def answer(self, name: str, maneuver: Maneuver):
        """Оператор обрав маневр. БПЛА почне його на наступному кроці, а на паузі — після «Старту»."""
        self._answers[name] = maneuver

    def _operator_answer(self, uav: UAV, options: list[Option]) -> Option | None:
        maneuver = self._answers.get(uav.name)
        return next((option for option in options if option.maneuver == maneuver), None)
