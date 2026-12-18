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
`spec/VERSION` records their version and source. Generated code in
`src/tesseractpro/_generated/` comes from them and is **never edited by hand**:

```sh
make sync-spec MONOREPO=<path to a checkout of the contract>   # copy the spec
make generate PYTHON=.venv/bin/python                          # regenerate models and events
```

`scripts/sync-spec.sh --url https://api.tesseractpro.io/v1` copies the published files instead.

`make generate` on an unchanged spec must leave the working tree unchanged. When the spec adds
an operation, add its method to both clients (`src/tesseractpro/resources/`) and to
`OPERATIONS` in `tests/test_operations.py`; that test fails until every `operationId` has a
method. A new schema needs a fixture in `spec/fixtures/<Schema>.json` (a list of valid
payloads); `tests/test_contract.py` checks every fixture and example against the schema and
the generated types.

## Pull requests

Use [Conventional Commits](https://www.conventionalcommits.org) for titles (`feat: …`,
`fix: …`). Never put API keys, tokens or account data in code, tests, issues or logs.

## CI and releases

GitHub Actions, all actions pinned by commit SHA, no secrets:

- **CI** (`.github/workflows/ci.yml`, every push and pull request): ruff and `mypy --strict`,
  `make generate` is a no-op, unit tests, contract tests and the examples on Python 3.10–3.13,
  and a build of the sdist and wheel. Dependencies come from `uv.lock`
  (`uv sync --locked`, the same as `pip install -e . --group dev`).
- **Spec sync** (`.github/workflows/spec-sync.yml`, daily and on demand): fetches
  `https://api.tesseractpro.io/v1/openapi.yaml` and `asyncapi.yaml` (the repository variable
  `SPEC_BASE_URL` overrides the base). When they differ from `spec/`, it regenerates, runs
  `make check` and opens a pull request `feat(spec): API spec <version>` from a
  `spec-sync/<version>-<hash>` branch. While the URL does not serve the spec, the run ends with
  a notice.
- **Release** (`.github/workflows/release.yml`, pushes to `main`): release-please keeps a
  release pull request with the next version (`src/tesseractpro/_version.py`) and
  `CHANGELOG.md`. Merging it tags `vX.Y.Z`, creates the GitHub release and attaches the sdist
  and wheel. The PyPI job uses trusted publishing (OIDC, no token) and runs only when the
  repository variable `PYPI_PUBLISH` is `true`; it needs a `pypi` environment and a trusted
  publisher on PyPI for `release.yml` first.

Both bots open pull requests with the workflow token, which needs "Allow GitHub Actions to
create and approve pull requests" (organization and repository settings, Actions > General).
Pull requests opened that way start no workflows on their own, so the bots dispatch CI on their
branch; if checks are still missing on such a pull request, close and reopen it to start CI.
