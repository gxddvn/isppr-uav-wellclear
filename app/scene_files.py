"""Файли сцени: карта й 3D-моделі. Читаються з диска один раз, коли програма стартує."""

import os
from dataclasses import dataclass, field

from PyQt6.QtGui import QImage

from app import texts
from app.errors import FILE_ERRORS, describe
from app.scene3d.kyiv_map import KyivMapLayer
from app.scene3d.model_loader import load_gltf_model
from core.objects import UAV, Obstacle
from core.paths import MAPS_DIR, MODELS_3D_DIR

MODEL_FOLDERS = {UAV.kind: "uav", Obstacle.kind: "plane"}


@dataclass
class SceneFiles:
    kyiv_map: KyivMapLayer
    meshes: dict = field(default_factory=dict)  # тип об'єкта → його 3D-модель
    errors: list[str] = field(default_factory=list)  # чого не прочитано і чому, словами для користувача


def load_scene_files() -> SceneFiles:
    """Зламаний файл не зупиняє програму: вона працює без нього, а причина лишається в errors."""
    files = SceneFiles(KyivMapLayer(str(MAPS_DIR / "kyiv_map.png")))
    _load_map(files)
    for kind, folder in MODEL_FOLDERS.items():
        try:
            files.meshes[kind] = load_gltf_model(str(MODELS_3D_DIR / folder / "scene.gltf"))
        except FILE_ERRORS as e:
            files.errors.append(describe(texts.MODEL_LOAD_FAILED.replace("{name}", folder), e))
    return files


def _load_map(files: SceneFiles) -> None:
    path = files.kyiv_map.texture_path
    files.kyiv_map.image = QImage(path)
    if files.kyiv_map.image.isNull():
        reason = ValueError(path) if os.path.exists(path) else FileNotFoundError(path)
        files.errors.append(describe(texts.MAP_IMAGE_FAILED, reason))
    try:
        files.kyiv_map.load(MAPS_DIR / "kyiv_map_bounds.json", MAPS_DIR / "kyiv_districts_clean.geojson")
    except FILE_ERRORS as e:
        files.errors.append(describe(texts.DISTRICTS_FAILED, e))
        return
    try:
        files.kyiv_map.import_min_altitudes(MAPS_DIR / "kyiv_min_altitudes.json")
    except FILE_ERRORS as e:
        files.errors.append(describe(texts.HEIGHTS_FAILED, e))
