from enum import Enum, auto

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QWheelEvent
from PyQt6.QtWidgets import QApplication

from core import config

from .camera import lowest_pitch, metres_per_pixel, view_of
from .picking import pick


class Action(Enum):
    """Що робить рух миші, доки кнопку натиснуто."""

    WAIT = auto()  # ще нічого: рука здригнулася, а не потягнула
    TURN_CAMERA = auto()
    MOVE_MODEL = auto()
    TURN_MODEL = auto()


class SceneMouseHandler:
    """
    Міксін: миша й тачпад у 3D-сцені.

    • натиснути на об'єкт — вибрати його, натиснути повз — зняти вибір
    • тягнути об'єкт — пересунути його по карті, із Shift — повернути; лише коли немає польоту
    • тягнути порожнє місце або тягнути правою чи середньою кнопкою — повернути камеру
    • коліщатко або два пальці на тачпаді — наблизити й віддалити
    """

    _button: Qt.MouseButton | None = None  # яка кнопка почала дію; решту кнопок до її кінця не чуємо
    _action = Action.WAIT

    def mousePressEvent(self, event: QMouseEvent):
        if self._button not in (None, event.button()) and event.buttons() & self._button:
            return
        self._end_action()  # відпускання попередньої кнопки сцена могла й не почути
        self._button = event.button()
        self._pressed_at = self._last_pos = event.position()
        self._action = Action.TURN_CAMERA
        if self._button == Qt.MouseButton.LeftButton:
            self._action = Action.WAIT
            self._grabbed, self._grabbed_at = pick(self, event.position().x(), event.position().y())
            if self._grabbed:
                self.picked.emit(self._grabbed)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._button is None:
            return
        if not event.buttons() & self._button:  # кнопку відпустили, коли сцена цього не чула: над іншим вікном
            self._end_action()
            return
        pos = event.position()
        if self._action == Action.WAIT:
            if (pos - self._pressed_at).manhattanLength() < QApplication.startDragDistance():
                return
            self._start_action(bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))

        moved = pos - self._last_pos
        if self._action == Action.TURN_CAMERA:
            self._turn_camera(moved)
        elif self._action == Action.MOVE_MODEL:
            self._move_model(pos)
        elif self._action == Action.TURN_MODEL:
            self._grabbed.rotation[1] += moved.x() * config.ROTATE_DEG_PER_PIXEL
        self._last_pos = pos
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() != self._button:
            return
        if self._action == Action.WAIT and self._grabbed is None:
            self.picked.emit(None)
        self._end_action()

    def wheelEvent(self, event: QWheelEvent):
        """Тачпад шле багато дрібних рухів, а рух убік — із нулем по вертикалі: наближаємо рівно настільки."""
        notches = event.angleDelta().y() / config.WHEEL_NOTCH
        nearest, farthest = config.CAMERA_DISTANCE_RANGE
        self.camera_distance = min(max(self.camera_distance * config.ZOOM_PER_NOTCH**notches, nearest), farthest)
        self.update()

    def _start_action(self, shift: bool):
        if self._grabbed is None or self.flight.in_progress:
            self._action = Action.TURN_CAMERA
        elif shift:
            self._action = Action.TURN_MODEL
        else:
            self._action = Action.MOVE_MODEL
            self._start_position = list(self._grabbed.position)
            self.held_target = self.camera_target  # інакше камера їхала б за БПЛА, і він не рухався б за курсором

    def _end_action(self):
        self._button = self._grabbed = self.held_target = None
        self._action = Action.WAIT
        self.update()

    def _turn_camera(self, moved: QPointF):
        """Сцена йде за курсором: потягнули праворуч — повернулася праворуч, униз — видно більше згори."""
        self.camera_yaw -= moved.x() * config.ROTATE_DEG_PER_PIXEL
        pitch = self.camera_pitch + moved.y() * config.ROTATE_DEG_PER_PIXEL
        self.camera_pitch = min(max(pitch, lowest_pitch(self)), config.CAMERA_PITCH_MAX)

    def _move_model(self, pos: QPointF):
        """По карті, висота лишається: точка, за яку взяли, іде за курсором, хоч як повернуто камеру."""
        view, pixel = view_of(self), metres_per_pixel(self, 1.0)
        offset = self._grabbed_at - view.eye
        depth = float(offset @ view.forward)
        slope = offset[1] / depth  # як круто камера бачить карту
        if abs(slope) < config.DRAG_FLATTEST:
            slope = -config.DRAG_FLATTEST
        # що вище курсор, то далі від камери точка на тій самій висоті; вище горизонту її вже немає
        rise = (self._pressed_at.y() - pos.y()) * pixel * view.up[1]
        depth /= min(max((slope + rise) / slope, 1 / config.DRAG_FARTHEST), config.DRAG_FARTHEST)
        aside, above = (pos.x() - self.width() / 2) * pixel, (self.height() / 2 - pos.y()) * pixel
        point = view.eye + depth * (view.forward + aside * view.right + above * view.up)
        x, y, z = self._start_position
        moved_x, _, moved_z = (point - self._grabbed_at).tolist()
        self._grabbed.position = [x + moved_x, y, z + moved_z]
