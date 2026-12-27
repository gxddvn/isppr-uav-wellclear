"""Типи повідомлень для TypeScript зі схеми, яку pydantic складає за класами Python."""

from typing import Any

from pydantic import TypeAdapter

from omyn.contract.messages import CONTRACT_VERSION, PAGE, PROGRAM
from omyn.core.config import STEP_S

HEADER = "// Створено з Python: uv run python -m omyn.contract. Руками не правити.\n"
Schema = dict[str, Any]


def types() -> str:
    """Файл ui/link/contract.ts."""
    page, page_parts = _schema(PAGE)
    program, program_parts = _schema(PROGRAM)
    parts = page_parts | program_parts
    declared = [_declare(name, parts[name]) for name in sorted(parts)]
    return "\n".join(
        [
            HEADER,
            f"export const CONTRACT_VERSION = {CONTRACT_VERSION};",
            f"export const STEP_S = {STEP_S};\n",
            *declared,
            f"export type PageMessage = {_object(page)};\n",
            f"export type Command = {_type(page['properties']['command'])};\n",
            f"export type ProgramMessage = {_type(program)};\n",
        ]
    )


def _schema(adapter: TypeAdapter[Any]) -> tuple[Schema, dict[str, Schema]]:
    # serialization: поля зі значенням за замовчуванням у повідомленні є завжди
    schema = adapter.json_schema(mode="serialization", ref_template="{model}")
    return schema, schema.pop("$defs", {})


def _declare(name: str, schema: Schema) -> str:
    if "enum" in schema:
        return f"export type {name} = {_type(schema)};\n"
    return f"export interface {name} {_object(schema)}\n"


def _object(schema: Schema) -> str:
    fields = [f"  readonly {name}: {_type(field)};" for name, field in schema["properties"].items()]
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
        case "array":
            return f"readonly {_type(schema['items'])}[]"
        case "integer" | "number":
            return "number"
        case "string" | "boolean" | "null" as simple:
            return str(simple)
    raise ValueError(f"Не знаю, як записати це в TypeScript: {schema}")
