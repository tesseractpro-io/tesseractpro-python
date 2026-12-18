# Contributing

## Setup

```sh
python3.11 -m venv .venv
.venv/bin/pip install -e . --group dev   # needs pip 25.1 or later for --group
```

The library supports Python 3.10 and later; regenerating models (below) needs 3.11 or later.

## Checks

```sh
make check PYTHON=.venv/bin/python
```

runs `ruff check`, `ruff format --check`, `mypy --strict` and `pytest`. The tests need no
network and no key: they run against a mock of the REST API built from `spec/openapi/v1.yaml`
(`tests/mock_api.py`), which rejects any request the spec does not allow and serves the
contract's examples, and against a small fake of the realtime server
(`tests/fake_centrifugo.py`). The examples in `examples/` run in the tests against both.

## The spec and generated code

`spec/openapi/v1.yaml` and `spec/asyncapi/v1.yaml` are pinned copies of the API contract;
`spec/VERSION` records their version and source commit. Generated code in
`src/tesseractpro/_generated/` comes from them and is **never edited by hand**:

```sh
make sync-spec MONOREPO=<path to a checkout of the contract>   # copy the spec
make generate PYTHON=.venv/bin/python                          # regenerate models and events
```

`make generate` on an unchanged spec must leave the working tree unchanged. When the spec adds
an operation, add its method to both clients (`src/tesseractpro/resources/`) and to
`OPERATIONS` in `tests/test_operations.py`; that test fails until every `operationId` has a
method. A new schema needs a fixture in `spec/fixtures/<Schema>.json` (a list of valid
payloads); `tests/test_contract.py` checks every fixture and example against the schema and
the generated types.

## Pull requests

Use [Conventional Commits](https://www.conventionalcommits.org) for titles (`feat: …`,
`fix: …`). Never put API keys, tokens or account data in code, tests, issues or logs.
