"""The pinned spec (spec/), loaded for validation in tests."""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "spec"
FIXTURES_DIR = SPEC_DIR / "fixtures"

# Base URIs for resolving references between the two documents.
OPENAPI_URI = "https://spec.invalid/openapi/v1.yaml"
ASYNCAPI_URI = "https://spec.invalid/asyncapi/v1.yaml"


@functools.cache
def openapi() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((SPEC_DIR / "openapi" / "v1.yaml").read_text())
    return data


@functools.cache
def asyncapi() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((SPEC_DIR / "asyncapi" / "v1.yaml").read_text())
    return data


@functools.cache
def registry() -> Registry[Any]:
    resources = [
        (OPENAPI_URI, Resource.from_contents(openapi(), default_specification=DRAFT202012)),
        (ASYNCAPI_URI, Resource.from_contents(asyncapi(), default_specification=DRAFT202012)),
    ]
    return Registry().with_resources(resources)


def validator(ref: str, document: str = OPENAPI_URI) -> Draft202012Validator:
    """A validator for a JSON pointer (`#/components/schemas/Drawing`) in a document."""
    return Draft202012Validator(
        {"$ref": document + ref}, registry=registry(), format_checker=FormatChecker()
    )


def schema_validator(name: str) -> Draft202012Validator:
    """A validator for a component schema of either document, by name."""
    if name in openapi()["components"]["schemas"]:
        return validator(f"#/components/schemas/{name}")
    return validator(f"#/components/schemas/{name}", ASYNCAPI_URI)


def resolve(node: dict[str, Any]) -> dict[str, Any]:
    """Follows a local `$ref` in the OpenAPI document (parameters, responses)."""
    while "$ref" in node:
        target: Any = openapi()
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def fixtures(name: str) -> list[Any]:
    data: list[Any] = json.loads((FIXTURES_DIR / f"{name}.json").read_text())
    return data


def operations() -> dict[str, tuple[str, str, dict[str, Any]]]:
    """operationId → (method, path template, operation)."""
    out: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for path, item in openapi()["paths"].items():
        for method, operation in item.items():
            out[operation["operationId"]] = (method.upper(), path, operation)
    return out
