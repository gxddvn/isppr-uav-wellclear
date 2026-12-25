"""Що сцена малює. Замість відеокарти виклики OpenGL записує RecordedGL: як це виглядає, видно лише очима."""

import math

import numpy as np
import pytest
from OpenGL import GL

from app.scene3d.model_loader import Model3D, load_gltf_model
from app.scene3d.scene3d import MODEL_CLASSES
from app.scene_files import MODEL_FOLDERS
from core import config
from core.paths import MODELS_3D_DIR
from core.risk_model import risk_at
from tests.ui import RecordedGL, open_scene
from tests.world import plane, uav

MESH = Model3D(np.eye(3), np.eye(3), np.eye(3), np.array([[0, 1, 2]]))  # один трикутник

BLENDED = (GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)


@pytest.fixture
def gl(monkeypatch):
    return RecordedGL(monkeypatch)


def names(calls):
    return [call[0] for call in calls]


def colors(calls):
    return [call for call in calls if call[0].startswith("glColor")]


def test_frame_frees_everything_it_creates(gl):
    scene = open_scene()
    for kind in MODEL_CLASSES:
        scene.add_model(kind)
    calls = names(gl.draw(scene))
    assert calls.count("gluNewQuadric") == calls.count("gluDeleteQuadric") == 2  # вежа й сфера


def test_fifty_models_added_and_deleted_leave_nothing_behind(gl):
    scene = open_scene()
    scene.meshes = dict.fromkeys(("UAV", "Obstacle"), MESH)
    prepared = 0
    for _ in range(3):
        for i in range(50):
            scene.add_model(list(MODEL_CLASSES)[i % len(MODEL_CLASSES)])
        prepared += names(gl.draw(scene)).count("glGenLists")
        scene.objects.clear()
        gl.draw(scene)
    assert prepared == len(scene.meshes)  # 3D-модель одна на всі апарати цього типу


# --- вигляд моделей ---
@pytest.mark.parametrize("folder", MODEL_FOLDERS.values())
def test_model_keeps_the_normals_and_colors_of_its_file(folder):
    model = load_gltf_model(str(MODELS_3D_DIR / folder / "scene.gltf"))
    assert np.ptp(model.vertices, axis=0).max() == pytest.approx(50)
    assert np.linalg.norm(model.normals, axis=1) == pytest.approx(1)
    assert model.normals.shape == model.colors.shape == model.vertices.shape
    assert model.faces.max() < len(model.vertices)
    assert 0 <= model.colors.min() < 0.1 < 0.7 < model.colors.max() <= 1  # є і темні деталі, і світлі


@pytest.mark.parametrize("kind", MODEL_FOLDERS)
def test_model_flies_nose_first(kind):
    """Хвіст — найвище місце обох моделей. На сцені він має бути позаду, коли апарат летить на північ (вісь z)."""
    vertices = load_gltf_model(str(MODELS_3D_DIR / MODEL_FOLDERS[kind] / "scene.gltf")).vertices
    x, _, z = vertices[vertices[:, 1] > 0.9 * vertices[:, 1].max()].mean(axis=0)  # кілів два, беремо середину
    yaw = math.radians(MODEL_CLASSES[kind].model_yaw)
    assert z * math.cos(yaw) - x * math.sin(yaw) < -5


def test_plane_takes_its_colors_from_the_texture():
    model = load_gltf_model(str(MODELS_3D_DIR / "plane" / "scene.gltf"))
    assert len(np.unique(model.colors, axis=0)) > 100


@pytest.fixture
def full(gl):
    """Сцена з усіма типами об'єктів і картою."""

    class Texture:
        def bind(self):
            gl.calls.append(("bind",))

        def release(self):
            gl.calls.append(("release",))

    scene = open_scene(min_altitude=30)
    scene.meshes = dict.fromkeys(MODEL_FOLDERS, MESH)
    scene.kyiv_map.texture = Texture()
    for kind in MODEL_CLASSES:
        scene.add_model(kind)
    gl.draw(scene)  # на першому кадрі ще й готуються моделі
    return scene


def test_map_is_drawn_in_its_own_colors(gl, full):
    calls = gl.draw(full)
    picture = calls[calls.index(("bind",)) : calls.index(("release",))]
    assert picture[1:3] == [("glColor3f", 1.0, 1.0, 1.0), ("glBegin", GL.GL_QUADS)]


def test_transparent_things_do_not_make_the_picture_itself_transparent(gl, full):
    """Вікно ще раз змішало б таку картинку зі своїм тлом: біла карта ставала пурпуровою."""
    full.initializeGL()
    calls = [*gl.calls, *gl.draw(full)]
    [blending] = [call for call in calls if call[0].startswith("glBlendFunc")]
    assert blending == ("glBlendFuncSeparate", *BLENDED, GL.GL_ONE, GL.GL_ONE_MINUS_SRC_ALPHA)


def test_sun_stays_where_it_is_when_the_camera_turns(gl, full):
    calls = names(gl.draw(full))
    assert calls.index("glLightfv") > calls.index("glMultMatrixf")  # після камери: координати світу, а не екрана


@pytest.mark.parametrize("kind", MODEL_CLASSES)
def test_selected_object_of_any_kind_gets_an_outline(gl, full, kind):
    without = gl.draw(full)
    full.select_model(next(obj for obj in full.objects if obj.kind == kind))
    with_outline = gl.draw(full)
    shape = {"CylinderModel": "gluCylinder", "SphereModel": "gluSphere"}.get(kind, "glCallList")
    outline = with_outline[len(without) :]  # після всього, інакше її закрили б інші об'єкти
    assert colors(with_outline[: len(without)]) == colors(without)  # сам об'єкт кольору не міняє
    assert ("glPolygonMode", GL.GL_FRONT_AND_BACK, GL.GL_LINE) in outline
    assert names(outline).count(shape) == 2  # раз — де об'єкт на екрані, другий — смужка навколо


@pytest.mark.parametrize("selected", [None, *MODEL_CLASSES])
def test_frame_leaves_the_settings_as_they_were(gl, full, selected):
    """Забутий перемикач міняв би вигляд того, що намальовано далі."""
    full.select_model(next((obj for obj in full.objects if obj.kind == selected), None))
    switches, masks = {}, {}
    for name, *args in gl.draw(full):
        if name in ("glEnable", "glDisable"):
            switches[args[0]] = name == "glEnable"
        if name in ("glDepthMask", "glColorMask", "glLineWidth", "glPolygonMode"):
            masks[name] = args[-1]
    assert switches[GL.GL_LIGHTING] and switches[GL.GL_DEPTH_TEST]
    assert switches.get(GL.GL_COLOR_MATERIAL, True) and not switches.get(GL.GL_STENCIL_TEST, False)
    assert masks == masks | {"glDepthMask": GL.GL_TRUE, "glLineWidth": 1.0}
    assert masks.get("glColorMask", GL.GL_TRUE) and masks.get("glPolygonMode", GL.GL_FILL) == GL.GL_FILL


# --- зони ---
def ring_borders(calls):
    """Радіус кожного кільця, яке намальовано: найдальша від центру точка між glBegin і glEnd."""
    borders, points = [], []
    for name, *args in calls:
        if name == "glBegin":
            points = [] if args == [GL.GL_TRIANGLE_STRIP] else None
        elif name == "glVertex3f" and points is not None:
            points.append(math.hypot(args[0], args[2]))
        elif name == "glEnd" and points:
            borders.append(max(points))
    return borders


@pytest.mark.parametrize("zoom", [100, 40_000])
def test_rings_end_where_the_alarm_level_changes(gl, zoom):
    scene = open_scene([uav()])
    scene.camera_distance = zoom  # здалеку апарат збільшено, а кільця мають лишатися справжніми
    red, yellow, green = ring_borders(gl.draw(scene))
    zones = scene.flight.uav.safe_zones

    def risk(distance):
        return risk_at(np.array([distance]), zones)[0]

    assert risk(red) == pytest.approx(config.DANGER_RISK)
    assert risk(yellow) == pytest.approx(config.WARNING_RISK)
    assert risk(green - 1) > risk(green) == 0


@pytest.mark.parametrize("ring, level", [(0, config.DANGER_RISK), (1, config.WARNING_RISK)])
def test_plane_on_the_ring_raises_the_alarm_and_behind_it_does_not(gl, ring, level):
    border = ring_borders(gl.draw(open_scene([uav()])))[ring]
    risks = []
    for distance in (border - 0.5, border + 0.5):
        flight = open_scene([uav(), plane(x=distance, course=0, speed=120)]).flight  # летить поруч із тією ж швидкістю
        risks.append(flight.risk_of(flight.uav))
    assert risks[0] > level > risks[1]


# --- райони ---
def test_districts_are_drawn_after_the_models_and_do_not_hide_what_comes_next(gl, full):
    calls = gl.draw(full)
    last_model = max(i for i, call in enumerate(calls) if call[0] in ("gluSphere", "gluCylinder"))
    districts = full.kyiv_map.district_dl
    drawn = [i for i, call in enumerate(calls) if call[0] == "glCallList" and call[1] in districts]
    assert len(drawn) == len(districts) == 10
    assert min(drawn) > last_model
    before = [call for call in calls[: min(drawn)] if call[0] == "glDepthMask"]
    assert before[-1] == ("glDepthMask", GL.GL_FALSE)


def test_hole_in_a_district_is_drawn_as_a_hole(gl, full):
    """GLU лишає дірку порожньою, лише коли її контур передано разом із зовнішнім, в одному багатокутнику."""
    full.kyiv_map.drawn_altitudes = None
    calls = names(gl.draw(full))
    contours, ends = [], [i for i, name in enumerate(calls) if name == "gluTessEndPolygon"]
    for start, end in zip([0, *ends], ends, strict=False):
        contours.append(calls[start:end].count("gluTessBeginContour"))
    assert contours == [len(district.polygons) for district in full.kyiv_map.districts]
    assert max(contours) == 2
