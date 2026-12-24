import json
import os

import trimesh


class ModelFileError(ValueError):
    """Файл моделі є, але 3D-моделі в ньому немає."""


def load_gltf_model(path: str, scale_target=50.0):
    """
    Завантажує модель .gltf або .glb, центрує її в (0,0,0) і масштабує.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if path.endswith(".gltf"):
        with open(path, encoding="utf-8") as f:
            json.load(f)  # на зламаний gltf trimesh відповідає «немає файлу model.gltf»

    try:
        mesh = trimesh.load(path)
        if isinstance(mesh, trimesh.Scene):
            mesh = trimesh.util.concatenate(mesh.dump())
    except (AssertionError, AttributeError, LookupError, TypeError) as e:  # так trimesh реагує на зламаний вміст
        raise ModelFileError(path) from e
    mesh.apply_translation(-mesh.centroid)

    scale = scale_target / max(mesh.extents) if max(mesh.extents) > 0 else 1.0
    mesh.apply_scale(scale)
    return mesh
