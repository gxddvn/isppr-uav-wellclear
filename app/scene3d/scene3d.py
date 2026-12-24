import copy
import logging
import math
import os

import numpy as np
from OpenGL.GL import (
    GL_AMBIENT,
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_COLOR_MATERIAL,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_DIFFUSE,
    GL_LIGHT0,
    GL_LIGHTING,
    GL_NORMALIZE,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_POSITION,
    GL_SMOOTH,
    GL_SRC_ALPHA,
    glBlendFunc,
    glClear,
    glClearColor,
    glEnable,
    glLightfv,
    glLoadIdentity,
    glShadeModel,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from PyQt6.QtWidgets import QInputDialog, QMessageBox

from app import texts
from app.errors import FILE_ERRORS, describe
from core import config
from core.paths import MAPS_DIR, MODELS_3D_DIR
from core.risk_model import compute_collaborative_risk, compute_distance, hybrid_decision

from .base_model import BaseModel3D
from .camera import apply_camera, set_projection
from .draw_utils import create_display_list, draw_grid
from .kyiv_map import KyivMapLayer
from .model_loader import load_gltf_model
from .mouse_events import SceneMouseHandler
from .obstacle import Obstacle
from .static_obstacle import CylinderModel, SphereModel
from .uav import UAV

logger = logging.getLogger(__name__)


class Scene3D(QOpenGLWidget, SceneMouseHandler):
    def __init__(self, parent=None, ml_system=None):
        super().__init__(parent)

        self.kyiv_map = KyivMapLayer(
            texture_path=str(MAPS_DIR / "kyiv_map.png"),
            geojson_path=str(MAPS_DIR / "kyiv_districts_clean.geojson"),
            bounds_path=str(MAPS_DIR / "kyiv_map_bounds.json"),
        )

        self.setMinimumSize(800, 600)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.ml_system = ml_system

        # Камера
        self.camera_distance = config.CAMERA_DISTANCE
        self.camera_yaw = config.CAMERA_YAW
        self.camera_pitch = config.CAMERA_PITCH
        self.initial_states = {}

        self.min_altitude_margin = config.MIN_ALTITUDE_MARGIN

        self.load_errors = list(self.kyiv_map.load_errors)
        self.mesh_uav = self._load_mesh(str(MODELS_3D_DIR / "uav" / "scene.gltf"))
        self.mesh_plane = self._load_mesh(str(MODELS_3D_DIR / "plane" / "scene.gltf"))

        # --- Масив моделей у сцені ---
        self.objects = []
        if self.mesh_uav:
            self.objects.append(
                UAV(
                    "UAV #1",
                    self.mesh_uav,
                )
            )
        if self.mesh_plane:
            self.objects.append(
                Obstacle(
                    "Plane #1",
                    self.mesh_plane,
                )
            )

        # --- Ініціалізація стартових координат ---
        for obj in self.objects:
            self.initial_states[obj.name] = (obj.position.copy(), obj.rotation.copy())

        # --- Поточний вибір ---
        self.selected = None

        # --- Симуляція ---
        self.is_simulating = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_simulation_step)
        self.sim_speed = 1.0  # множник швидкості
        self.apply_model_altitudes()

    def _load_mesh(self, path: str):
        """Завантажує модель. Якщо не вийшло, запам'ятовує помилку, щоб головне вікно її показало."""
        try:
            return load_gltf_model(path)
        except FILE_ERRORS as e:
            name = os.path.basename(os.path.dirname(path))
            self.load_errors.append(describe(texts.MODEL_LOAD_FAILED.replace("{name}", name), e))
            return None

    def generate_unique_name(self, base_name: str) -> str:
        """
        Генерує унікальне ім'я для нового об'єкта.
        Наприклад: UAV #1, UAV #2, Obstacle #1, Obstacle #2.
        """
        existing_names = {obj.name for obj in self.objects}
        counter = 1
        name = f"{base_name} #{counter}"
        while name in existing_names:
            counter += 1
            name = f"{base_name} #{counter}"
        return name

    def initializeGL(self):
        glClearColor(0.1, 0.1, 0.12, 1.0)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_NORMALIZE)
        glEnable(GL_COLOR_MATERIAL)
        glShadeModel(GL_SMOOTH)

        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glLightfv(GL_LIGHT0, GL_POSITION, [1.0, 1.0, 1.0, 0.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE, [1.0, 1.0, 1.0, 1.0])
        glLightfv(GL_LIGHT0, GL_AMBIENT, [0.2, 0.2, 0.2, 1.0])

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        self.kyiv_map.load_texture_qt()

        for obj in self.objects:
            if obj.mesh:
                obj.display_list = create_display_list(obj.mesh)

    def resizeGL(self, w, h):
        set_projection(w, h)

    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        apply_camera(self)

        draw_grid(step=500)

        if self.kyiv_map:
            self.kyiv_map.draw()
            self.kyiv_map.draw_min_altitude_boxes()

        for obj in self.objects:
            obj.draw(selected=(self.selected == obj))

        # --- Траєкторії для UAV та Obstacle ---
        for obj in self.objects:
            obj.draw_trajectory()

    def add_model(self, model_type: str):
        model = None

        if model_type == "UAV":
            mesh = self.mesh_uav
            name = self.generate_unique_name("UAV")
            model = UAV(name, mesh, [0, 0, 0], [0, 0, 0])

            if mesh:
                model.display_list = create_display_list(mesh)

        elif model_type == "Obstacle":
            mesh = self.mesh_plane
            name = self.generate_unique_name("Plane")
            model = Obstacle(name, mesh, [0, 0, 0], [0, 0, 0])

            if mesh:
                model.display_list = create_display_list(mesh)

        elif model_type == "Cylinder":
            name = self.generate_unique_name("Cylinder")
            model = CylinderModel(
                name, position=[0, 0, 0], radius=config.CYLINDER_RADIUS, height=config.CYLINDER_HEIGHT
            )

        elif model_type == "Sphere":
            name = self.generate_unique_name("Sphere")
            model = SphereModel(name, position=[0, 0, 0], diameter=config.SPHERE_DIAMETER)

        else:
            logger.error("Невідомий тип моделі: %s", model_type)
            return None

        self.objects.append(model)
        self.update()
        return model

    def get_objects_data(self):
        """Отримує дані про всі об’єкти на сцені."""
        data = []
        for obj in self.objects:
            data.append(
                {
                    "id": obj.name,
                    "type": obj.__class__.__name__,
                    "position": list(obj.position),
                    "rotation": list(obj.rotation),
                    "altitude": getattr(obj, "altitude", 0),
                    "speed": getattr(obj, "speed", 0),
                    "move_vector": list(getattr(obj, "move_vector", [0, 0, 0])),
                }
            )
        return data

    def load_objects_from_template(self, objects_data):
        """Очищає сцену та відновлює об’єкти із шаблону."""
        self.objects.clear()
        self.objects = []

        for obj_data in objects_data:
            model_type = obj_data["type"]
            name = obj_data["id"]
            position = obj_data["position"]
            rotation = obj_data["rotation"]

            altitude = obj_data.get("altitude", position[1])
            speed = obj_data.get("speed", 0.0)
            move_vector = obj_data.get("move_vector", [0, 0, 1])

            if model_type == "UAV":
                mesh = self.mesh_uav
                obj = UAV(name, mesh, position, rotation)
            elif model_type == "Obstacle":
                mesh = self.mesh_plane
                obj = Obstacle(name, mesh, position, rotation)
            else:
                logger.warning("Шаблон: пропущено %s, тип %s невідомий", name, model_type)
                continue

            obj.altitude = altitude
            obj.speed = speed
            obj.move_vector = move_vector

            if mesh:
                obj.display_list = create_display_list(mesh)

            self.objects.append(obj)
            logger.debug("Шаблон: додано %s, висота %s, швидкість %s, напрям %s", name, altitude, speed, move_vector)

        # 🔹 Оновлюємо початковий стан для Stop
        self.initial_states.clear()
        for obj in self.objects:
            self.initial_states[obj.name] = (obj.position.copy(), obj.rotation.copy())

        # Оновлюємо позиції по висотах і перемальовуємо
        self.apply_model_altitudes()
        self.update()

        # ✅ Оновлення списку у ModelBrowser
        if hasattr(self, "model_browser") and self.model_browser:
            self.model_browser.refresh_list()
            if self.model_browser.list.count() > 0:
                self.model_browser.list.setCurrentRow(0)

        logger.info("Шаблон завантажено, об'єктів: %d", len(self.objects))

    def select_model(self, obj: BaseModel3D):
        """Вибір моделі зі сцени."""
        self.selected = obj
        self.update()

    def update_initial_state(self, obj: BaseModel3D):
        """Оновлює початкову позицію та поворот моделі після змін."""
        # 🔹 Синхронізуємо позицію з висотою перед збереженням
        obj.position[1] = obj.altitude
        self.initial_states[obj.name] = (obj.position.copy(), obj.rotation.copy())
        logger.debug("Новий початковий стан %s: %s", obj.name, obj.position)

    def start_simulation(self):
        if self.ml_system is None:
            QMessageBox.warning(self, texts.ERROR, texts.NO_NETWORK)
            return
        if not any(isinstance(obj, UAV) for obj in self.objects):
            QMessageBox.warning(self, texts.ERROR, texts.NO_UAV)
            return
        if not self.can_start_simulation():
            QMessageBox.warning(self, texts.ERROR, texts.CANNOT_START)
            return

        self.apply_model_altitudes()

        for obj in self.objects:
            if isinstance(obj, UAV):
                min_alt = self.get_local_min_altitude_for(obj)
                if obj.altitude < min_alt:
                    QMessageBox.warning(
                        self,
                        texts.ERROR,
                        texts.BELOW_MIN_ALTITUDE.format(name=obj.name, altitude=min_alt),
                    )
                    return

        self.is_simulating = True
        self.timer.start(round(config.STEP_S * 1000))
        logger.info("Симуляцію запущено")

    def pause_simulation(self):
        self.is_simulating = False
        self.timer.stop()
        logger.info("Симуляцію призупинено")

    def resume_simulation(self):
        self.is_simulating = True
        self.timer.start(round(config.STEP_S * 1000))
        logger.info("Симуляцію продовжено")

    def stop_simulation(self):
        self.is_simulating = False
        self.timer.stop()
        for obj in self.objects:
            if obj.name in self.initial_states:
                pos, rot = self.initial_states[obj.name]
                obj.position = pos.copy()
                obj.rotation = rot.copy()
        self.update()
        logger.info("Симуляцію зупинено")

    def can_start_simulation(self):
        """Перевірка, чи всі об’єкти мають speed і altitude"""
        for obj in self.objects:
            if isinstance(obj, (CylinderModel, SphereModel)):
                continue
            if obj.speed <= 0 or obj.altitude <= 0:
                return False
        return True

    def handle_warning_zone(self, uav, obstacles):
        def _normalize(v):
            norm = math.sqrt(sum(c * c for c in v))
            return [c / norm if norm > 0 else 0.0 for c in v]

        base_forward = [0, 0, 1]

        candidate_moves = [
            {"name": texts.CLIMB, "direction": [0, 1, 0], "base_vector": base_forward.copy()},
            {"name": texts.DESCEND, "direction": [0, -1, 0], "base_vector": base_forward.copy()},
            {"name": texts.LEFT, "direction": [-1, 0, 0], "base_vector": base_forward.copy()},
            {"name": texts.RIGHT, "direction": [1, 0, 0], "base_vector": base_forward.copy()},
        ]

        evaluated = []

        for move in candidate_moves:
            temp_uav = copy.deepcopy(uav)
            for _ in range(config.WARNING_MAX_STEPS):
                temp_uav.altitude += move["direction"][1] * config.WARNING_ALTITUDE_STEP
                temp_uav.move_vector = [
                    b + move["direction"][0] * config.WARNING_SIDE_STEP for b in move["base_vector"]
                ]
                temp_uav.move_vector = _normalize(temp_uav.move_vector)

                risk = compute_collaborative_risk(
                    temp_uav,
                    obstacles,
                    self.ml_system,
                    min_altitude=self.get_local_min_altitude_for(temp_uav),
                )

                if risk < config.WARNING_RISK:
                    evaluated.append(
                        {
                            "name": move["name"],
                            "altitude": temp_uav.altitude,
                            "move_vector": temp_uav.move_vector,
                            "risk": round(risk, 3),
                        }
                    )
                    break
            else:
                evaluated.append(
                    {
                        "name": move["name"],
                        "altitude": temp_uav.altitude,
                        "move_vector": temp_uav.move_vector,
                        "risk": round(risk, 3),
                    }
                )

        return evaluated

    def handle_danger_zone(self, uav, obstacles):
        """
        Обирає безпечний маневр для UAV, з пріоритетом на збільшення вертикального розриву.
        Якщо існують кандидати, які для ВСІХ перешкод збільшують |vert_diff| -> вибираємо лише серед них.
        Інакше застосовуємо звичайну оцінку, але з жорсткою пеналізацією за зменшення вертикального розриву.
        Замість миттєвої зміни висоти задаємо uav.target_altitude (плавне наближення робиться в move_model).
        """

        def _normalize(v):
            norm = math.sqrt(sum(c * c for c in v))
            return [c / norm if norm > 0 else 0.0 for c in v]

        base_forward = [0, 0, 1]

        candidate_moves = [
            {
                "name": texts.CLIMB,
                "altitude": uav.altitude + config.DANGER_ALTITUDE_STEP,
                "move_vector": base_forward.copy(),
            },
            {
                "name": texts.DESCEND,
                "altitude": max(self.get_local_min_altitude_for(uav), uav.altitude - config.DANGER_ALTITUDE_STEP),
                "move_vector": base_forward.copy(),
            },
            {"name": texts.LEFT, "altitude": uav.altitude, "move_vector": [-config.DANGER_SIDE_SHIFT, 0, 1]},
            {"name": texts.RIGHT, "altitude": uav.altitude, "move_vector": [config.DANGER_SIDE_SHIFT, 0, 1]},
        ]
        for move in candidate_moves:
            move["move_vector"] = _normalize(move["move_vector"])

        moves_increase_separation = []
        orig_vert_diffs = [uav.altitude - obs.altitude for obs in obstacles] if obstacles else [0.0]

        for move in candidate_moves:
            increases_all = True
            worst_delta = None
            for obs_idx, obs in enumerate(obstacles):
                orig = orig_vert_diffs[obs_idx]
                new = move["altitude"] - obs.altitude
                delta = abs(new) - abs(orig)
                if worst_delta is None or delta < worst_delta:
                    worst_delta = delta
                if delta <= 0.0:
                    increases_all = False
            if increases_all:
                moves_increase_separation.append(move)

        eval_moves = moves_increase_separation if moves_increase_separation else candidate_moves

        payoff_matrix = np.zeros((len(eval_moves), len(obstacles)))

        for i, move in enumerate(eval_moves):
            temp_uav = copy.deepcopy(uav)
            temp_uav.altitude = move["altitude"]
            temp_uav.move_vector = move["move_vector"]

            mv_norm = _normalize(temp_uav.move_vector)
            speed_ms = max(temp_uav.speed / config.KMH_PER_MS, config.MIN_FORECAST_SPEED)
            dx = mv_norm[0] * speed_ms * config.LOOKAHEAD_S
            dz = mv_norm[2] * speed_ms * config.LOOKAHEAD_S

            total_risk = 0.0
            total_vert_penalty = 0.0
            for obs in obstacles:
                proj_pos = [temp_uav.position[0] + dx, temp_uav.position[1], temp_uav.position[2] + dz]
                hor_dist = compute_distance([proj_pos[0], 0, proj_pos[2]], [obs.position[0], 0, obs.position[2]])
                new_vert = temp_uav.altitude - obs.altitude
                orig_vert = uav.altitude - obs.altitude

                risk = compute_collaborative_risk(
                    uav, obstacles, self.ml_system, min_altitude=self.get_local_min_altitude_for(uav)
                )

                vert_delta = abs(new_vert) - abs(orig_vert)
                if vert_delta < 0:
                    total_vert_penalty += -vert_delta

                vert_change_toward_obs = max(0.0, abs(orig_vert) - abs(new_vert))
                risk += vert_change_toward_obs * config.CLOSER_PENALTY
                if new_vert > config.ABOVE_BONUS_FROM:
                    risk -= config.ABOVE_BONUS

                risk += 1.0 / (hor_dist + config.DISTANCE_EPSILON)
                if temp_uav.altitude <= self.get_local_min_altitude_for(uav) + self.min_altitude_margin:
                    risk += config.LOW_PENALTY
                if temp_uav.altitude - uav.altitude > config.STEEP_CLIMB_FROM:
                    risk += config.STEEP_CLIMB_PENALTY

                total_risk += risk

            if not moves_increase_separation:
                total_risk += total_vert_penalty * config.NO_SEPARATION_FACTOR

            payoff_matrix[i, :] = total_risk
            logger.debug("Оцінка «%s»: висота %s, ризик %.3f", move["name"], move["altitude"], total_risk)

        current_risk = compute_collaborative_risk(
            uav, obstacles, self.ml_system, min_altitude=self.get_local_min_altitude_for(uav)
        )
        decision_index, strategy = hybrid_decision(payoff_matrix, current_risk)
        chosen_move = eval_moves[int(decision_index)]

        uav.target_altitude = max(self.get_local_min_altitude_for(uav), chosen_move["altitude"])
        uav.move_vector = _normalize(chosen_move["move_vector"])
        uav._maneuver_hold_ticks = int(config.MANEUVER_HOLD_S / config.STEP_S)
        logger.info(
            "Маневр «%s» обрала програма: до висоти %.1f, %s", chosen_move["name"], uav.target_altitude, strategy
        )

    def update_simulation_step(self):
        try:
            self._simulation_step()
        except Exception:
            self.pause_simulation()  # інакше та сама помилка повторюватиметься кожні 50 мс
            raise

    def _simulation_step(self):
        uav = next((o for o in self.objects if isinstance(o, UAV)), None)
        obstacles = [o for o in self.objects if isinstance(o, Obstacle)]
        if not uav:
            logger.warning("На сцені немає БПЛА")
            self.pause_simulation()
            return

        risk = compute_collaborative_risk(
            uav, obstacles, self.ml_system, min_altitude=self.get_local_min_altitude_for(uav)
        )
        logger.info("Ризик %.3f", risk)

        if hasattr(uav, "_maneuver_in_progress") and uav._maneuver_in_progress:
            for obj in self.objects:
                self.move_model(obj)
            self.update()
            current_risk = compute_collaborative_risk(
                uav, obstacles, self.ml_system, min_altitude=self.get_local_min_altitude_for(uav)
            )
            if current_risk < config.WARNING_RISK or current_risk >= config.DANGER_RISK:
                uav._maneuver_in_progress = False
            return

        if risk < config.WARNING_RISK:
            for obj in self.objects:
                self.move_model(obj)
            self.update()
            return

        elif risk < config.DANGER_RISK:
            self.pause_simulation()

            evaluated = self.handle_warning_zone(uav, obstacles)

            options = [texts.MANEUVER_OPTION.format(name=m["name"], percent=int(m["risk"] * 100)) for m in evaluated]

            choice, ok = QInputDialog.getItem(
                self, texts.WARNING_ZONE_TITLE, texts.WARNING_ZONE_QUESTION, options, 0, False
            )

            if ok:
                idx = options.index(choice)
                move = evaluated[idx]

                uav.target_altitude = move["altitude"]
                uav.move_vector = move["move_vector"]
                uav._maneuver_in_progress = True
                self.resume_simulation()

        else:
            if hasattr(uav, "_maneuver_hold_ticks") and uav._maneuver_hold_ticks > 0:
                uav._maneuver_hold_ticks -= 1
            else:
                self.handle_danger_zone(uav, obstacles)

        for obj in self.objects:
            if isinstance(obj, (UAV, Obstacle)):
                self.move_model(obj)

        self.update()

    def get_movement_vector(self, obj):
        yaw_rad = math.radians(-obj.rotation[1])
        lx, ly, lz = obj.move_vector

        fx = math.cos(yaw_rad) * lx - math.sin(yaw_rad) * lz
        fz = math.sin(yaw_rad) * lx + math.cos(yaw_rad) * lz
        fy = ly
        return [fx, fy, fz]

    def move_model(self, obj):
        """
        Рух моделі по x/z згідно move_vector, і поступова корекція висоти до obj.target_altitude.
        Максимальна зміна висоти за крок — config.CLIMB_PER_STEP.
        """
        speed_ms = (obj.speed / config.KMH_PER_MS) * config.STEP_S * self.sim_speed
        fx, fy, fz = self.get_movement_vector(obj)
        obj.position[0] += fx * speed_ms
        obj.position[2] += fz * speed_ms

        if not hasattr(obj, "target_altitude"):
            obj.target_altitude = getattr(obj, "altitude", obj.position[1])

        target = max(obj.target_altitude, self.get_local_min_altitude_for(obj))

        diff = target - obj.altitude
        if abs(diff) <= 1e-6:
            change = 0.0
        else:
            change = math.copysign(min(abs(diff), config.CLIMB_PER_STEP), diff)
        new_alt = obj.altitude + change

        obj.altitude = new_alt
        obj.position[1] = max(new_alt, self.get_local_min_altitude_for(obj))

    def apply_model_altitudes(self):
        """Оновлює висоту моделей відповідно до параметрів altitude і ініціалізує target_altitude."""
        for obj in self.objects:
            obj.position[1] = obj.altitude
            obj.target_altitude = obj.altitude
        self.update()

    def on_district_heights_updated(self, mapping: dict):
        self.update()

    def get_local_min_altitude_for(self, obj: BaseModel3D):
        """
        Мінімальна висота району під об'єктом разом із запасом min_altitude_margin.
        """
        district_min = self.kyiv_map.get_min_altitude(obj.position[0], obj.position[2])
        return district_min + self.min_altitude_margin
