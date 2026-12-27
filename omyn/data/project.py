"""
Файл проєкту: місто, апарати з маршрутами, перешкоди, висоти районів і хто маневрує.

Поля ті самі, що й у сценарії ядра. Коли вони зміняться, старі файли мають відкриватися й далі: збільш VERSION і
навчи read_text старої версії. Зразок кожної версії лежить у tests/projects.
"""

import json
import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Final, Literal

from pydantic import TypeAdapter, ValidationError

from omyn.core.world import Aircraft, City, Control, District, Fault, Obstacle, Scenario, find_fault
from omyn.data.old_project import OldProject, modernized

VERSION: Final = 1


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


FILE: TypeAdapter[_File] = TypeAdapter(_File)
OLD: TypeAdapter[OldProject] = TypeAdapter(OldProject)


def read_project(path: Path, kyiv: tuple[District, ...] = ()) -> Project:
    """kyiv — райони Києва: у старих файлах вони записані за назвою."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ProjectError(ProjectProblem.NOT_A_PROJECT) from error
    except OSError as error:
        raise ProjectError(ProjectProblem.CANNOT_READ) from error
    project = read_text(text, kyiv)
    return project if project.name else Project(path.stem, project.scenario)


def write_project(path: Path, project: Project) -> None:
    """Спершу записуємо поруч, а тоді підміняємо: якщо щось піде не так, старий файл лишиться цілим."""
    text = write_text(project)
    draft = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        try:
            with draft.open("w", encoding="utf-8", newline="\n") as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            draft.replace(path)
        finally:
            draft.unlink(missing_ok=True)
    except OSError as error:
        raise ProjectError(ProjectProblem.CANNOT_WRITE) from error


def read_text(text: str, kyiv: tuple[District, ...] = ()) -> Project:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise ProjectError(ProjectProblem.NOT_A_PROJECT) from error
    match data:
        case {"format": "omyn", "version": int(version)} if version > VERSION:
            raise ProjectError(ProjectProblem.NEWER_PROGRAM)
        case {"format": "omyn"}:
            file = _checked(FILE, data)
            project = Project(file.name, _scenario(file))
        case {"objects": list()} if "format" not in data:
            old = _checked(OLD, data)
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
