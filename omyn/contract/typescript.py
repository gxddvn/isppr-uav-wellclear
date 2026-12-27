"""Типи повідомлень для TypeScript зі схеми, яку pydantic складає за класами Python."""

import json
from typing import Any, Literal

from pydantic import TypeAdapter

from omyn.contract.messages import CONTRACT_VERSION, PAGE, PROGRAM
from omyn.core import config
from omyn.core.config import Zone
from omyn.core.world import DRONES, LIMITS, Kind
from omyn.data.demos import Demo

HEADER = "// Створено з Python: uv run python -m omyn.contract. Руками не правити.\n"
Schema = dict[str, Any]


def types() -> str:
    """Файл ui/link/contract.ts."""
    page, page_parts = _schema(PAGE, "validation")
    program, program_parts = _schema(PROGRAM, "serialization")
    for part in program_parts.values():
        part["required"] = list(part.get("properties", ()))  # від програми всі поля приходять завжди
    parts = page_parts | program_parts
    declared = [_declare(name, parts[name]) for name in sorted(parts)]
    return "\n".join(
        [
            HEADER,
            f"export const CONTRACT_VERSION = {CONTRACT_VERSION};",
            f"export const STEP_S = {config.STEP_S};",
            f"export const FORECAST_S = {config.FORECAST_S:g};",
            f"export const RATES = [{', '.join(f'{rate:g}' for rate in config.RATES)}] as const;\n",
            _zones(),
            _new_objects(),
            *declared,
            f"export type PageMessage = {_object(page)};\n",
            f"export type Command = {_type(page['properties']['command'])};\n",
            f"export type ProgramMessage = {_type(program)};\n",
        ]
    )


def _zones() -> str:
    """Безпечні відстані навколо апаратів і від краю перешкоди, метри."""
    drone, manned = (config.WELL_CLEAR_DRONES, config.NMAC_DRONES), (config.WELL_CLEAR_MANNED, config.NMAC_MANNED)
    sizes = {kind.value: drone if kind in DRONES else manned for kind in Kind}
    sizes["obstacle"] = config.WELL_CLEAR_OBSTACLE, config.NMAC_OBSTACLE
    rows = [f"  {name}: {{ well_clear: {_zone(big)}, nmac: {_zone(small)} }}," for name, (big, small) in sizes.items()]
    return "\n".join(["export const SAFE = {", *rows, "} as const;\n"])


def _new_objects() -> str:
    """Хто не зависає, а ще з якою висотою й розміром з'являється нове: інакше на сцені воно б підстрибнуло."""
    altitudes = [f"{kind}: {config.NEW_ALTITUDE.get(kind, config.NEW_DRONE_ALTITUDE):g}" for kind in Kind]
    sizes = [f"{kind}: {{ top: {top:g}, radius: {radius:g} }}" for kind, (top, radius) in config.NEW_SIZE.items()]
    cannot_hover = json.dumps([kind.value for kind in Kind if LIMITS[kind].slowest > 0])
    return "\n".join(
        [
            f"export const DEMOS: readonly Demo[] = {json.dumps(list(Demo))};",
            f"export const CANNOT_HOVER: readonly Kind[] = {cannot_hover};",
            f"export const NEW_ALTITUDE = {{ {', '.join(altitudes)} }} as const;",
            f"export const NEW_SIZE = {{ {', '.join(sizes)} }} as const;",
            f"export const HIGHEST = {config.HIGHEST:g};",
            f"export const WIDEST = {config.WIDEST:g};\n",
        ]
    )


def _zone(zone: Zone) -> str:
    return f"{{ radius: {zone.radius:g}, height: {zone.height:g} }}"


def _schema(
    adapter: TypeAdapter[Any], mode: Literal["validation", "serialization"]
) -> tuple[Schema, dict[str, Schema]]:
    schema = adapter.json_schema(mode=mode, ref_template="{model}")
    return schema, schema.pop("$defs", {})


def _declare(name: str, schema: Schema) -> str:
    if "enum" in schema:
        return f"export type {name} = {_type(schema)};\n"
    return f"export interface {name} {_object(schema)}\n"


def _object(schema: Schema) -> str:
    fields = []  # у команді поле зі значенням за замовчуванням можна не писати
    for name, field in schema["properties"].items():
        optional = name not in schema.get("required", ()) and "const" not in field
        fields.append(f"  readonly {name}{'?' if optional else ''}: {_type(field)};")
    return "\n".join(["{", *fields, "}"])


def _type(schema: Schema) -> str:
    if "$ref" in schema:
        return str(schema["$ref"])
    if "const" in schema:
        return f'"{schema["const"]}"'
    if "enum" in schema:
        return " | ".join(f'"{value}"' for value in schema["enum"])
    if options := schema.get("oneOf") or schema.get("anyOf"):
        return " | ".join(_type(option) for option in options)
    match schema.get("type"):
        case "array" if "prefixItems" in schema:
            return f"readonly [{', '.join(map(_type, schema['prefixItems']))}]"
        case "array":
            item = _type(schema["items"])
            return f"readonly ({item})[]" if "|" in item or item.startswith("readonly") else f"readonly {item}[]"
        case "object":
            return f"Readonly<Record<string, {_type(schema['additionalProperties'])}>>"
        case "integer" | "number":
            return "number"
        case "string" | "boolean" | "null" as simple:
            return str(simple)
    raise ValueError(f"Не знаю, як записати це в TypeScript: {schema}")
