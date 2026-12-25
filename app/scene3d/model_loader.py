import json
import os
from dataclasses import dataclass

import numpy as np
import trimesh
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage

DEFAULT_COLOR = (0.7, 0.7, 0.7)
TEXTURE_SIZE = 512  # до скількох точок зменшити текстуру: колір потрібен лише у вершинах, а дрібне рябить


class ModelFileError(ValueError):
    """Файл моделі є, але 3D-моделі в ньому немає."""


@dataclass
class Model3D:
    """3D-модель для відеокарти. Перші три масиви мають по рядку на вершину, faces — по рядку на трикутник."""

    vertices: np.ndarray
    normals: np.ndarray  # куди дивиться поверхня: від цього залежить, як на неї лягає світло
    colors: np.ndarray  # червоний, зелений і синій від 0 до 1
    faces: np.ndarray  # номери вершин


def load_gltf_model(path: str, scale_target=50.0) -> Model3D:
    """
    Завантажує модель .gltf або .glb, центрує її в (0,0,0) і масштабує.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    try:
        textures = _load_textures(path) if path.endswith(".gltf") else {}
        scene = trimesh.load_scene(path)
        parts = [_part(scene, node, textures) for node in scene.graph.nodes_geometry]
        if not parts:
            raise ModelFileError(path)
        starts = np.cumsum([0] + [len(part.vertices) for part in parts[:-1]])
        model = Model3D(
            np.concatenate([part.vertices for part in parts]),
            np.concatenate([part.normals for part in parts]),
            np.concatenate([part.colors for part in parts]),
            np.concatenate([part.faces + start for part, start in zip(parts, starts, strict=True)]),
        )
    except (AssertionError, AttributeError, LookupError, TypeError) as e:  # так trimesh реагує на зламаний вміст
        raise ModelFileError(path) from e

    model.vertices -= trimesh.Trimesh(model.vertices, model.faces, process=False).centroid
    size = np.ptp(model.vertices, axis=0).max()
    model.vertices *= scale_target / size if size > 0 else 1.0
    return model


def _part(scene: trimesh.Scene, node: str, textures: dict[str, np.ndarray]) -> Model3D:
    """Частина моделі на своєму місці, з нормалями й кольором із файлу."""
    place, name = scene.graph[node]
    mesh = scene.geometry[name]
    normals = mesh.vertex_normals @ np.linalg.inv(place[:3, :3])  # так нормалі лишаються перпендикулярними
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    return Model3D(
        trimesh.transform_points(mesh.vertices, place),
        normals / np.where(lengths > 0, lengths, 1.0),
        _colors(mesh, textures),
        np.asarray(mesh.faces),
    )


def _colors(mesh: trimesh.Trimesh, textures: dict[str, np.ndarray]) -> np.ndarray:
    """Колір кожної вершини: з текстури матеріалу, а якщо її немає, то сам колір матеріалу."""
    material = getattr(mesh.visual, "material", None)
    uv = getattr(mesh.visual, "uv", None)
    pixels = textures.get(getattr(material, "name", ""))
    if pixels is not None and uv is not None:
        # рядки картинки йдуть згори вниз, а v росте вгору
        column, row = (np.stack([uv[:, 0], 1 - uv[:, 1]]) % 1 * TEXTURE_SIZE).astype(int)
        return pixels[row, column] / 255
    color = np.array(DEFAULT_COLOR)
    factor = getattr(material, "baseColorFactor", None)
    if factor is not None:
        # glTF записує цей колір лінійним, а екран чекає sRGB: без переведення модель удвічі темніша, ніж має бути
        color = np.asarray(factor[:3]) / 255
        color = np.where(color <= 0.0031308, color * 12.92, 1.055 * color ** (1 / 2.4) - 0.055)
    return np.tile(color, (len(mesh.vertices), 1))


def _load_textures(path: str) -> dict[str, np.ndarray]:
    """
    Назва матеріалу → точки його текстури. trimesh читає текстури лише з Pillow, якого програма не має.
    Без текстури модель лишається з кольором матеріалу, тож це не помилка.
    """
    with open(path, encoding="utf-8") as f:
        gltf = json.load(f)  # на зламаний gltf trimesh відповідає «немає файлу model.gltf»
    if not isinstance(gltf, dict):
        raise ModelFileError(path)
    textures = {}
    for material in gltf.get("materials", []):
        texture = material.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if texture:
            file = gltf["images"][gltf["textures"][texture["index"]]["source"]].get("uri", "")
            image = QImage(os.path.join(os.path.dirname(path), file))
            if not image.isNull():
                textures[material.get("name", "")] = _pixels(image)
    return textures


def _pixels(image: QImage) -> np.ndarray:
    """Рядки, стовпці, три кольори від 0 до 255."""
    smooth = Qt.TransformationMode.SmoothTransformation
    image = image.scaled(TEXTURE_SIZE, TEXTURE_SIZE, transformMode=smooth).convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(image.constBits().asstring(image.sizeInBytes()), dtype=np.uint8)
    return rows.reshape(TEXTURE_SIZE, image.bytesPerLine())[:, : TEXTURE_SIZE * 3].reshape(
        TEXTURE_SIZE, TEXTURE_SIZE, 3
    )
