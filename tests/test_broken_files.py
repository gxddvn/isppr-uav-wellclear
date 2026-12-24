"""Зламаний чи відсутній файл дає зрозуміле повідомлення, а програма працює далі."""

import json
import logging
import shutil
import sys
from unittest import mock

import pytest
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from app import errors, scene_files, texts
from app import main as main_module
from app.widgets.district_heights_panel import DistrictHeightsPanel
from core.paths import MAPS_DIR, ML_MODELS_DIR, MODEL_SCALER_PATH, MODEL_WEIGHTS_PATH, MODELS_3D_DIR, TEMPLATES_DIR
from ml.ml_system import LOAD_ERRORS, MLSystem
from tests.ui import open_scene
from tests.world import kyiv_map, plane, uav

NOT_JSON = "це не JSON {"


@pytest.fixture
def messages(monkeypatch):
    """Тексти вікон із повідомленнями замість самих вікон."""
    shown = []
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda parent, title, text, *args: shown.append(text))
    return shown


@pytest.fixture
def maps(tmp_path, monkeypatch):
    folder = tmp_path / "maps"
    shutil.copytree(MAPS_DIR, folder)
    monkeypatch.setattr(scene_files, "MAPS_DIR", folder)
    return folder


@pytest.fixture
def models(tmp_path, monkeypatch):
    folder = tmp_path / "models"
    shutil.copytree(MODELS_3D_DIR, folder)
    monkeypatch.setattr(scene_files, "MODELS_3D_DIR", folder)
    return folder


def load_errors():
    return scene_files.load_scene_files().errors


def test_program_files_are_fine():
    assert load_errors() == []


# --- карта ---
@pytest.mark.parametrize("name", ["kyiv_map_bounds.json", "kyiv_districts_clean.geojson"])
@pytest.mark.parametrize(
    "content, reason",
    [
        (NOT_JSON, texts.FILE_NOT_JSON),
        ("{}", "немає поля"),
        ("[]", texts.FILE_BROKEN),
        (None, "немає файлу"),
    ],
)
def test_broken_districts(maps, name, content, reason):
    (maps / name).unlink() if content is None else (maps / name).write_text(content, encoding="utf-8")
    [message] = load_errors()
    assert message.startswith("Не вдалося завантажити райони")
    assert reason in message


@pytest.mark.parametrize("content, reason", [(b"not a picture", texts.FILE_BROKEN), (None, "немає файлу")])
def test_broken_map_image(maps, content, reason):
    image = maps / "kyiv_map.png"
    image.unlink() if content is None else image.write_bytes(content)
    [message] = load_errors()
    assert message.startswith("Не вдалося завантажити картинку карти")
    assert reason in message


# --- моделі ---
@pytest.mark.parametrize(
    "file, content, reason",
    [
        ("scene.gltf", NOT_JSON.encode(), texts.FILE_NOT_JSON),
        ("scene.gltf", bytes(range(256)), texts.FILE_NOT_JSON),
        ("scene.gltf", b"{}", texts.FILE_BROKEN),
        ("scene.gltf", b"[]", texts.FILE_BROKEN),
        ("scene.gltf", None, "немає файлу"),
        ("scene.bin", b"\0" * 1000, texts.FILE_BROKEN),
        ("scene.bin", None, "немає файлу"),
    ],
)
def test_broken_model(models, file, content, reason):
    path = models / "plane" / file
    path.unlink() if content is None else path.write_bytes(content)
    [message] = load_errors()
    assert message.startswith("Не вдалося завантажити модель «plane»")
    assert reason in message


# --- вікно показує все, що не завантажилось ---
def test_window_opens_and_lists_everything_broken(maps, models, messages):
    (maps / "kyiv_map.png").write_bytes(b"")
    (maps / "kyiv_map_bounds.json").write_text(NOT_JSON, encoding="utf-8")
    (models / "uav" / "scene.gltf").write_text(NOT_JSON, encoding="utf-8")
    with mock.patch.object(main_module, "MLSystem", side_effect=EOFError):
        window = main_module.MainWindow()
    assert messages == []
    QApplication.processEvents()  # повідомлення відкривається саме, щойно програма почала працювати
    [text] = messages
    assert window.flight.network is None
    for part in ("картинку карти", "райони", "модель «uav»", "нейромережу"):
        assert part in text


@pytest.mark.parametrize("path", [MODEL_WEIGHTS_PATH, MODEL_SCALER_PATH], ids=["weights", "scaler"])
@pytest.mark.parametrize("content", [b"", b"hello world"])
def test_broken_network_files_are_expected_errors(tmp_path, path, content):
    folder = tmp_path / "models"
    shutil.copytree(ML_MODELS_DIR, folder)
    (folder / path.name).write_bytes(content)
    with pytest.raises(LOAD_ERRORS):
        MLSystem(model_dir=str(folder))


# --- шаблон і висоти ---
@pytest.mark.parametrize(
    "content, reason",
    [
        (NOT_JSON, texts.FILE_NOT_JSON),
        ("{}", "немає поля «objects»"),
        ("[]", texts.FILE_BROKEN),
        ('{"name": "x", "objects": [{"type": "UAV"}]}', "немає поля «id»"),
        (None, "немає файлу"),
    ],
)
def test_broken_template(tmp_path, messages, content, reason):
    path = tmp_path / "broken.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    main_module.TemplatesPanel(open_scene())._load_template_from_path(str(path))
    [message] = messages
    assert message.startswith("Не вдалося завантажити шаблон")
    assert reason in message


@pytest.mark.parametrize("content", [NOT_JSON, "[]", "{}", '{"Печерський район": "високо"}'])
def test_broken_heights_file_changes_nothing(tmp_path, content):
    city = kyiv_map(min_altitude=30)
    path = tmp_path / "heights.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(errors.FILE_ERRORS):
        city.import_min_altitudes(path)
    assert set(city.min_altitudes().values()) == {30}


def test_exported_heights_can_be_imported(tmp_path):
    city = kyiv_map(min_altitude=30)
    path = tmp_path / "heights.json"
    city.export_min_altitudes(path)
    names = list(json.loads(path.read_text(encoding="utf-8")))
    path.write_text(json.dumps({names[0]: 70}), encoding="utf-8")
    city.import_min_altitudes(path)
    assert list(city.min_altitudes().values()) == [70] + [30] * (len(names) - 1)


def test_program_starts_with_a_height_for_every_district():
    heights = scene_files.load_scene_files().kyiv_map.min_altitudes()
    assert len(heights) == 10
    assert min(heights.values()) > 0


def test_missing_heights_leave_the_districts_working(maps):
    (maps / "kyiv_min_altitudes.json").unlink()
    files = scene_files.load_scene_files()
    [error] = files.errors
    assert error.startswith("Не вдалося прочитати мінімальні висоти")
    assert set(files.kyiv_map.min_altitudes().values()) == {0}


def test_template_keeps_the_district_heights(tmp_path, messages, monkeypatch):
    path = str(tmp_path / "scene.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (path, ""))
    main_module.TemplatesPanel(open_scene([uav()], min_altitude=30)).save_template()

    scene = open_scene([uav()])
    heights, templates = DistrictHeightsPanel(scene.kyiv_map), main_module.TemplatesPanel(scene)
    templates.template_loaded.connect(heights.reload_table)
    templates._load_template_from_path(path)
    assert set(scene.kyiv_map.min_altitudes().values()) == {30}
    assert heights.table.cellWidget(0, 1).value() == 30


def test_template_without_heights_leaves_them_alone(messages):
    scene = open_scene([uav()], min_altitude=30)
    main_module.TemplatesPanel(scene)._load_template_from_path(str(TEMPLATES_DIR / "Uav_Scenario_1.json"))
    assert set(scene.kyiv_map.min_altitudes().values()) == {30}


# --- старт пояснює, чому не летимо ---
@pytest.mark.parametrize(
    "objects, network, reason",
    [
        ([uav()], False, "no_network"),
        ([plane()], True, "no_uav"),
        ([uav(speed=0)], True, "not_set_up"),
        ([uav(y=20)], True, "too_low"),
        ([uav()], True, None),
    ],
)
def test_start_explains_refusal(messages, objects, network, reason):
    scene = open_scene(objects, min_altitude=30)
    if not network:
        scene.flight.network = None
    scene.start_simulation()
    assert messages == ([texts.START_PROBLEMS[reason].format(name="UAV #1", altitude=35, margin=5)] if reason else [])
    assert scene.is_simulating is (reason is None)


# --- усе непередбачене ---
@pytest.fixture
def hook(monkeypatch):
    monkeypatch.setattr(errors, "_shown", set())
    monkeypatch.setattr(sys, "excepthook", errors.on_unexpected_error)


def test_unexpected_error_in_step_is_shown_once_and_pauses(hook, messages, caplog):
    scene = open_scene([uav(), plane(z=600)])
    scene.start_simulation()
    scene.flight.network.predict = lambda features: 1 / 0

    loop = QEventLoop()
    QTimer.singleShot(250, loop.quit)  # за цей час програма встигла б зробити п'ять кроків
    with caplog.at_level(logging.CRITICAL):
        loop.exec()

    [message] = messages
    assert "ZeroDivisionError" in message
    assert not scene.is_simulating
    assert "ZeroDivisionError" in caplog.text


def test_same_error_does_not_open_second_window(hook, messages):
    for _ in range(3):
        try:
            raise RuntimeError("щось пішло не так")
        except RuntimeError as e:
            errors.on_unexpected_error(type(e), e, e.__traceback__)
    assert len(messages) == 1


def test_templates_in_repository_are_fine(messages):
    panel = main_module.TemplatesPanel(open_scene())
    for path in sorted(TEMPLATES_DIR.glob("*.json")):
        panel._load_template_from_path(str(path))
    assert messages
    assert all("завантажено!" in text for text in messages)
