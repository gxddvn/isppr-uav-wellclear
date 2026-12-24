from PyQt6.QtCore import Qt
from PyQt6.QtGui import QMouseEvent, QWheelEvent

from core import config


class SceneMouseHandler:
    """
    Міксін: обробка подій миші для 3D-сцени.
    Працює з об'єктами core.objects.SceneObject (self.selected.position, self.selected.rotation).
    Реалізовано:
        • перетягування моделі по X/Z
        • обертання моделі через Shift+ЛКМ
        • обертання камери (ПКМ або СКМ)
        • масштабування коліщатком
    """

    # -------------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent):
        pos = event.position()
        mx, my = pos.x(), pos.y()
        self.last_mouse_pos = pos

        # --- ЛКМ ---
        if event.button() == Qt.MouseButton.LeftButton:
            modifiers = event.modifiers()

            # === Shift + ЛКМ → обертання моделі ===
            if modifiers & Qt.KeyboardModifier.ShiftModifier and self.selected:
                self.is_rotating_model = True
                return

            # === ЛКМ без Shift → перетягування по X/Z ===
            if self.selected:
                self.is_dragging_model = True
                self.drag_start_pos = (mx, my)
                self.start_model_pos = list(self.selected.position)
                return

        # --- Середня або права кнопка → обертання камери ---
        elif event.button() in [Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton]:
            self.is_rotating_camera = True

    # -------------------------------------------------------------------------
    def mouseMoveEvent(self, event: QMouseEvent):
        cur = event.position()
        mx, my = cur.x(), cur.y()

        # === Перетягування моделі по X/Z ===
        if getattr(self, "is_dragging_model", False) and self.selected:
            dx = mx - self.drag_start_pos[0]
            dz = my - self.drag_start_pos[1]  # використовуємо Y миші як вісь Z

            factor = config.DRAG_METRES_PER_PIXEL * self.camera_distance / config.CAMERA_DISTANCE

            new_pos = list(self.start_model_pos)
            new_pos[0] = self.start_model_pos[0] - dx * factor
            new_pos[2] = self.start_model_pos[2] - dz * factor
            new_pos[1] = 0  # завжди на землі

            self.selected.position = new_pos
            self.update()
            self.last_mouse_pos = cur
            return

        # === Обертання моделі через Shift+ЛКМ ===
        if getattr(self, "is_rotating_model", False) and self.selected:
            dx = cur.x() - self.last_mouse_pos.x()
            yaw_delta = dx * config.ROTATE_DEG_PER_PIXEL
            self.selected.rotation[1] += yaw_delta  # змінюємо yaw (кут навколо Y)
            self.update()
            self.last_mouse_pos = cur
            return

        # === Обертання камери ===
        if getattr(self, "is_rotating_camera", False):
            dx = cur.x() - self.last_mouse_pos.x()
            dy = cur.y() - self.last_mouse_pos.y()
            self.camera_yaw += dx * config.ROTATE_DEG_PER_PIXEL
            self.camera_pitch -= dy * config.ROTATE_DEG_PER_PIXEL
            self.camera_pitch = max(-config.CAMERA_PITCH_MAX, min(config.CAMERA_PITCH_MAX, self.camera_pitch))
            self.update()
            self.last_mouse_pos = cur

    # -------------------------------------------------------------------------
    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() in [
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.MiddleButton,
            Qt.MouseButton.RightButton,
        ]:
            if self.selected and (
                getattr(self, "is_dragging_model", False) or getattr(self, "is_rotating_model", False)
            ):
                self.selected.position[1] = self.selected.altitude
                self.update()
            self.is_dragging_model = False
            self.is_rotating_model = False
            self.is_rotating_camera = False

    # -------------------------------------------------------------------------
    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y() / 120
        zoom_factor = config.ZOOM_IN if delta > 0 else config.ZOOM_OUT

        # Масштабування камери
        self.camera_distance *= zoom_factor
        nearest, farthest = config.CAMERA_DISTANCE_RANGE
        self.camera_distance = min(max(self.camera_distance, nearest), farthest)
        self.update()
