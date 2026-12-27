"""
Файл проєкту: місто, апарати з маршрутами, перешкоди, висоти районів і хто маневрує.

Поля ті самі, що й у сценарії ядра. Коли вони зміняться, старі файли мають відкриватися й далі: збільш VERSION і
навчи read_text старої версії. Зразок кожної версії лежить у tests/projects.
"""

from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import TypeAdapter, ValidationError

from omyn.core import config
from omyn.core.world import Aircraft, City, Control, District, Fault, FaultCode, Obstacle, Scenario, find_fault
from omyn.data.files import write_whole
from omyn.data.geography import Projection
from omyn.data.old_project import OldProject, modernized

VERSION: Final = 1
ENDING = ".omyn"  # стара програма писала .json, такі файли теж відкриваємо
MOST_BYTES = 50_000_000  # найбільша сцена важить кілька мегабайтів
MOST_OBJECTS = config.MOST_AIRCRAFT + config.MOST_OBSTACLES


@dataclass(frozen=True, slots=True)
class Project:
    name: str
    scenario: Scenario


class ProjectProblem(StrEnum):
    """Чому не вийшло. Словами це пояснює сторінка."""

    CANNOT_READ = "cannot_read"  # файлу немає або до нього немає доступу
    CANNOT_WRITE = "cannot_write"
    NOT_A_PROJECT = "not_a_project"  # це якийсь інший файл
    NEWER_PROGRAM = "newer_program"  # записала новіша програма
    DAMAGED = "damaged"  # наш, але чогось бракує або щось не так


class ProjectError(Exception):
    """Проєкт не відкрито або не записано. Сцена від цього не міняється."""

    def __init__(self, problem: ProjectProblem, where: str | None = None, fault: Fault | None = None) -> None:
        super().__init__(f"{problem}: {where or fault or ''}")
        self.problem = problem
        self.where = where  # поле файлу: aircraft.0.speed
        self.fault = fault  # числа прочитано, але на сцені такого бути не може


@dataclass(frozen=True, slots=True, kw_only=True)
class _File:
    """Так це лежить на диску."""

    format: Literal["omyn"]
    version: Literal[1]
    name: str
    city: City | None = None
    min_altitude: float
    districts: dict[str, float]
    control: Control
    aircraft: tuple[Aircraft, ...]
    obstacles: tuple[Obstacle, ...]


JSON: TypeAdapter[Any] = TypeAdapter(Any)
FILE: TypeAdapter[_File] = TypeAdapter(_File)
OLD: TypeAdapter[OldProject] = TypeAdapter(OldProject)


def read_project(path: Path, kyiv: tuple[District, ...]) -> Project:
    """kyiv — райони Києва: у старих файлах вони записані за назвою, і без цього списку їхні висоти загубляться."""
    try:
        if path.stat().st_size > MOST_BYTES:
            raise ProjectError(ProjectProblem.NOT_A_PROJECT)
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ProjectError(ProjectProblem.NOT_A_PROJECT) from error
    except OSError as error:
        raise ProjectError(ProjectProblem.CANNOT_READ) from error
    project = read_text(text, kyiv)
    return project if project.name else Project(path.stem, project.scenario)


def write_project(path: Path, project: Project) -> None:
    content = write_text(project).encode()
    try:
        write_whole(path, content)
    except OSError as error:
        raise ProjectError(ProjectProblem.CANNOT_WRITE) from error


def read_text(text: str, kyiv: tuple[District, ...]) -> Project:
    try:
        data = JSON.validate_json(text)  # не json.loads: той пропускає половинки символів, які потім не записати
    except ValueError as error:
        raise ProjectError(ProjectProblem.NOT_A_PROJECT) from error
    match data:
        case {"format": "omyn", "version": int(version)} if version > VERSION:
            raise ProjectError(ProjectProblem.NEWER_PROGRAM)
        case {"format": "omyn"}:
            file = _checked(FILE, data)
            project = Project(file.name, _scenario(file))
        case {"objects": list()} if "format" not in data:
            old = _checked(OLD, data)
            if len(old.objects) > MOST_OBJECTS:
                raise ProjectError(ProjectProblem.DAMAGED, fault=Fault(FaultCode.TOO_MANY, most=MOST_OBJECTS))
            project = Project(old.name.removesuffix(".json"), modernized(old, kyiv))
        case _:
            raise ProjectError(ProjectProblem.NOT_A_PROJECT)
    if fault := find_fault(project.scenario):
        raise ProjectError(ProjectProblem.DAMAGED, fault=fault)
    return project


def write_text(project: Project) -> str:
    scenario = project.scenario
    file = _File(
        format="omyn",
        version=VERSION,
        name=project.name,
        city=scenario.city,
        min_altitude=scenario.min_altitude,
        districts=dict(scenario.districts),
        control=scenario.control,
        aircraft=scenario.aircraft,
        obstacles=scenario.obstacles,
    )
    return FILE.dump_json(file, indent=2, exclude_none=True).decode() + "\n"


def moved_to(city: City, scenario: Scenario) -> Scenario:
    """
    Той самий сценарій на карті, яку завантажено на цьому комп'ютері. Її центр міг трохи відрізнятися від центру
    в автора проєкту, а метри рахуємо саме від нього.
    """
    if scenario.city is None or scenario.city.center == city.center:
        return replace(scenario, city=city)
    dx, dy = Projection(*city.center).to_metres(*scenario.city.center)
    return replace(
        scenario,
        city=city,
        aircraft=tuple(
            replace(
                one,
                start=replace(one.start, x=one.start.x + dx, y=one.start.y + dy),
                route=tuple(replace(point, x=point.x + dx, y=point.y + dy) for point in one.route),
            )
            for one in scenario.aircraft
        ),
        obstacles=tuple(replace(one, x=one.x + dx, y=one.y + dy) for one in scenario.obstacles),
    )


def _scenario(file: _File) -> Scenario:
    return Scenario(
        aircraft=file.aircraft,
        obstacles=file.obstacles,
        city=file.city,
        min_altitude=file.min_altitude,
        districts=file.districts,
        control=file.control,
    )


def _checked[Kind](shape: TypeAdapter[Kind], data: Any) -> Kind:
    try:
        return shape.validate_python(data)
    except ValidationError as error:
        where = ".".join(map(str, error.errors()[0]["loc"]))
        raise ProjectError(ProjectProblem.DAMAGED, where=where) from error
