"""Contract tests: the fixtures in spec/fixtures/ are valid for their schema, decode
into the generated types and encode back to something the schema accepts."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import BaseModel, TypeAdapter

from tesseractpro import _realtime
from tesseractpro._generated import events, models

from . import spec

OPENAPI_SCHEMAS = sorted(spec.openapi()["components"]["schemas"])
ASYNCAPI_SCHEMAS = sorted(spec.asyncapi()["components"]["schemas"])
ALL_SCHEMAS = OPENAPI_SCHEMAS + ASYNCAPI_SCHEMAS


def _generated_type(name: str) -> Any:
    """The generated class or type alias of a schema; `None` for scalar schemas that
    the generator inlines (enums, `NextCursor`, `Version` …)."""
    return getattr(models, name, None) or getattr(events, name, None)


def _is_object(name: str) -> bool:
    schemas = {
        **spec.openapi()["components"]["schemas"],
        **spec.asyncapi()["components"]["schemas"],
    }
    schema = schemas[name]
    return schema.get("type") == "object" or "allOf" in schema


def test_every_schema_has_fixtures() -> None:
    missing = [name for name in ALL_SCHEMAS if not (spec.FIXTURES_DIR / f"{name}.json").exists()]
    assert not missing, f"schemas without fixtures: {missing}"


def test_every_object_schema_has_a_model() -> None:
    missing = [
        name
        for name in ALL_SCHEMAS
        if _is_object(name) and not isinstance(_generated_type(name), type)
    ]
    assert not missing, f"object schemas without a generated model: {missing}"


@pytest.mark.parametrize("name", ALL_SCHEMAS)
def test_fixtures_round_trip(name: str) -> None:
    validator = spec.schema_validator(name)
    generated = _generated_type(name)
    for payload in spec.fixtures(name):
        errors = [e.message for e in validator.iter_errors(payload)]
        assert not errors, f"fixture of {name} is invalid: {errors}"
        if generated is None:
            continue
        if isinstance(generated, type) and issubclass(generated, BaseModel):
            value = generated.model_validate(payload)
            encoded = value.model_dump(mode="json", exclude_unset=True)
        else:
            adapter: TypeAdapter[Any] = TypeAdapter(generated)
            encoded = adapter.dump_python(adapter.validate_python(payload), mode="json")
        errors = [e.message for e in validator.iter_errors(encoded)]
        assert not errors, f"{name} re-encoded is invalid: {errors}"


def test_unknown_fields_and_enum_values_are_tolerated() -> None:
    drawing = dict(spec.fixtures("Drawing")[0], added_later={"x": 1})
    assert models.Drawing.model_validate(drawing).id
    trade = dict(spec.fixtures("Trade")[0], side="auction")
    assert models.Trade.model_validate(trade).side == "auction"
    problem = dict(spec.fixtures("Problem")[0], code="some-new-code")
    assert models.Problem.model_validate(problem).code == "some-new-code"


def _rest_examples() -> list[tuple[str, str, Any]]:
    """(operationId, schema name, example value) of every response example."""
    out: list[tuple[str, str, Any]] = []
    for op_id, (_, _, operation) in spec.operations().items():
        for status, response in operation["responses"].items():
            for media in spec.resolve(response).get("content", {}).values():
                name = media["schema"]["$ref"].rsplit("/", 1)[-1]
                for example in media.get("examples", {}).values():
                    out.append((f"{op_id} {status}", name, spec.resolve(example)["value"]))
    return out


def _message_examples() -> list[tuple[str, str, Any]]:
    """(message, channel, example payload) of every realtime message example."""
    out: list[tuple[str, str, Any]] = []
    for channel_name, channel in spec.asyncapi()["channels"].items():
        for message_name, ref in channel["messages"].items():
            message = spec.asyncapi()["components"]["messages"][ref["$ref"].rsplit("/", 1)[-1]]
            for example in message.get("examples", []):
                out.append((message_name, channel_name, example["payload"]))
    return out


def test_every_success_response_has_an_example() -> None:
    covered = {label.split()[0] for label, _, _ in _rest_examples()}
    with_body = {
        op_id
        for op_id, (_, _, operation) in spec.operations().items()
        if any(
            s.startswith("2") and spec.resolve(r).get("content")
            for s, r in operation["responses"].items()
        )
    }
    assert with_body <= covered


@pytest.mark.parametrize(("label", "name", "value"), _rest_examples(), ids=lambda v: str(v)[:40])
def test_rest_examples_decode(label: str, name: str, value: Any) -> None:
    errors = [e.message for e in spec.schema_validator(name).iter_errors(value)]
    assert not errors, f"{label}: example invalid: {errors}"
    model = getattr(models, name)
    encoded = model.model_validate(value).model_dump(mode="json", exclude_unset=True)
    assert not list(spec.schema_validator(name).iter_errors(encoded))


CHANNEL_TYPES = {
    "quotes": _realtime._QUOTE_TYPES,
    "candles": _realtime._CANDLE_TYPES,
    "trades": _realtime._TRADES_TYPES,
    "layouts": _realtime._LAYOUT_TYPES,
    "drawings": _realtime._DRAWING_TYPES,
    "orders": _realtime._ORDER_TYPES,
    "fills": _realtime._FILL_TYPES,
    "positions": _realtime._POSITION_TYPES,
    "tradingAccounts": _realtime._TRADING_ACCOUNT_TYPES,
}


def test_every_channel_is_typed() -> None:
    assert set(spec.asyncapi()["channels"]) == set(CHANNEL_TYPES)


@pytest.mark.parametrize(("message", "channel", "payload"), _message_examples())
def test_message_examples_decode(message: str, channel: str, payload: Any) -> None:
    event = _realtime.parse_event(payload, CHANNEL_TYPES[channel])
    assert event is not None, f"{message} on {channel} is not a known event"
    assert event.model_dump(mode="json", exclude_unset=True)["type"] == payload["type"]
