# Structure (Slice 1)

Every file, what it holds, and its owner Unit. No file has two owners. Unit 01 creates every `src/bench/**` module as a stub copied from `interfaces/`; from then on the listed owner owns it and fills its bodies. Root config files are given in full in `## Root config files`; Unit 01 writes them verbatim.

## Tree

| Path | Holds | Owner |
|---|---|---|
| `.python-version` | `3.14` | 01 |
| `.gitignore` | Ignore rules (full text below) | 01 |
| `pyproject.toml` | Package metadata, dev tools, tool config (full text below) | 01 |
| `.github/workflows/ci.yml` | CI workflow (full text below) | 01 |
| `scripts/blueprint-credentials.sh` | Credentials wizard; written by the Lead during drafting, owned by no Unit |
| `scripts/check_interfaces.py` | Interface drift check (see `materials.md`, Commands) | 01 |
| `src/bench/__init__.py` | Package docstring only | 01 |
| `src/bench/model.py` | Shared value types; copied verbatim from `interfaces/bench/model.py` | 01 |
| `src/bench/errors.py` | Every exception class; copied verbatim from `interfaces/bench/errors.py` | 01 |
| `src/bench/config.py` | Secret loading and repository asset paths | 02 |
| `src/bench/catalog.py` | Probe catalog loader | 03 |
| `catalog/probes/smoke-edit/probe.toml` | The smoke Probe's definition | 03 |
| `catalog/probes/smoke-edit/fixture/greeting.txt` | The smoke Probe's fixture repository | 03 |
| `catalog/probes/smoke-edit/check/check.sh` | The smoke Probe's Check | 03 |
| `src/bench/sandbox.py` | Docker lifecycle: per-Run network, proxy, collector, Harness container, Check container | 04 |
| `docker/harness/Dockerfile` | Harness image (Debian slim plus tools; no Harness binaries, no secrets) | 04 |
| `src/bench/telemetry.py` | Headline Run Metrics from a Run's telemetry file | 05 |
| `docker/proxy/addon.py` | mitmproxy addon writing `egress.jsonl` | 05 |
| `docker/collector/config.yaml` | OTEL collector config: OTLP traces, metrics, and logs in, egress log tail in, one JSONL file out | 05 |
| `src/bench/adapters/__init__.py` | Adapter registry | 06 |
| `src/bench/adapters/omp.py` | omp Adapter | 06 |
| `docker/harness/omp-config.yml` | omp config mounted into the Harness container | 06 |
| `src/bench/report.py` | `run.json` read/write and the Suite report | 07 |
| `src/bench/executor.py` | One Run end to end | 08 |
| `src/bench/scheduler.py` | Suite id, Run planning, serial Suite execution | 09 |
| `src/bench/cli.py` | `bench` command line | 09 |
| `src/bench/__main__.py` | `python -m bench` entry | 09 |
| `tests/conftest.py` | Shared fixtures and the marker gates (`docker`, `internet`), harness image, tmp runs dir, fixed clock; copied verbatim from `interfaces/tests/conftest.py` | 01 |
| `tests/fakes/__init__.py` | Empty | 01 |
| `tests/fakes/fake_adapter.py` | Scripted stand-in Harness (see `interfaces/tests/fakes/fake_adapter.py`) | 01 |
| `tests/fixtures/catalog/probes/edit-ok/…` | Test Probe: fixture, Check, `probe.toml` (fixtures manifest) | 01 |
| `tests/fixtures/catalog/probes/slow/…` | Test Probe with a 3 s cap (fixtures manifest) | 01 |
| `tests/fixtures/catalog-bad/…` | Malformed Probes for catalog rows (fixtures manifest) | 01 |
| `tests/fixtures/telemetry/…` | Recorded telemetry files (fixtures manifest) | 01 |
| `tests/fixtures/omp/…` | Recorded omp JSON-mode stdout (fixtures manifest) | 01 |
| `tests/test_config.py` | Rows `CFG-*` | 01 |
| `tests/test_catalog.py` | Rows `CAT-*` | 01 |
| `tests/test_sandbox.py` | Rows `SBX-*` (Docker) | 01 |
| `tests/test_telemetry.py` | Rows `TEL-*` | 01 |
| `tests/test_adapter_omp.py` | Rows `OMP-*` | 01 |
| `tests/test_report.py` | Rows `REP-*` | 01 |
| `tests/test_executor.py` | Rows `EXE-*` (Docker) | 01 |
| `tests/test_cli.py` | Rows `CLI-*` | 01 |
| `tests/acceptance/test_probe_run.py` | Rows `A*` from `tests/acceptance.md` (Docker) | 01 |
| `tests/test_sheets.py` | Row `SHT-01` from `tests/sheets.md` | 01 |
| `tests/test_import_dag.py` | Rows `SHT-02`, `SHT-03` from `tests/sheets.md` | 01 |
| `tests/test_interfaces.py` | Rows `INT-*` from `tests/interfaces.md` | 01 |

`runs/` is output, ignored by git, and owned by no Unit.

Shared test helpers live only in `tests/conftest.py` and `tests/fakes/`. A helper used by one test module only (for example `_docker`, `_ps`, `_nets`, and the A04 wrapper adapter) is private to that module and needs no file of its own (`conventions.md`, Tests).

## Module boundaries

Every `bench.*` → `bench.*` import edge in `src/bench/**` is listed below, one row per module; anything else is forbidden. `tests/test_import_dag.py` (`tests/sheets.md` SHT-02, SHT-03) parses this table and fails on any extra or missing edge and on any import cycle. An edge counts wherever the import statement sits (module top level, function body, `if TYPE_CHECKING:` block). `from bench import x` is an edge to `bench.x` when `x` is a module, else to `bench`. Standard-library imports are not listed.

`model` and `errors` are leaf modules. `cli` is the composition root; only `__main__` imports it, and only `cli` imports `scheduler`.

| Module | Imports |
|---|---|
| `bench` | none |
| `bench.model` | none |
| `bench.errors` | none |
| `bench.config` | `bench.errors` |
| `bench.catalog` | `bench.errors`, `bench.model` |
| `bench.telemetry` | `bench.errors`, `bench.model` |
| `bench.report` | `bench.errors`, `bench.model` |
| `bench.sandbox` | `bench.errors`, `bench.model` |
| `bench.adapters.omp` | `bench.errors`, `bench.model` |
| `bench.adapters` | `bench.adapters.omp`, `bench.model` |
| `bench.executor` | `bench.config`, `bench.errors`, `bench.model`, `bench.report`, `bench.sandbox`, `bench.telemetry` |
| `bench.scheduler` | `bench.executor`, `bench.model` |
| `bench.cli` | `bench.adapters`, `bench.catalog`, `bench.config`, `bench.errors`, `bench.model`, `bench.report`, `bench.scheduler` |
| `bench.__main__` | `bench.cli` |

## Root config files

### `.python-version`

```
3.14
```

### `.gitignore`

```
.env
.venv/
__pycache__/
*.egg-info/
.mypy_cache/
.ruff_cache/
.pytest_cache/
runs/
```

### `pyproject.toml`

```toml
[build-system]
requires = ["setuptools==84.2.1"]
build-backend = "setuptools.build_meta"

[project]
name = "agent-test-bench"
version = "0.1.0"
description = "Run coding-agent Harnesses against Tasks and Probes in containers."
requires-python = ">=3.14"
dependencies = []

[project.optional-dependencies]
dev = ["pytest==9.2.0", "ruff==0.17.6", "mypy==2.4.1"]

[project.scripts]
bench = "bench.cli:entry"

[tool.setuptools.packages.find]
where = ["src"]

[tool.ruff]
target-version = "py314"
line-length = 100
extend-exclude = ["docs/blueprint"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP", "D", "S", "SIM", "RUF"]
ignore = ["D107", "S603", "S607"]

[tool.ruff.lint.pydocstyle]
convention = "pep257"

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "D"]
"docker/**" = ["D"]

[tool.mypy]
strict = true
disallow_any_explicit = true
mypy_path = ["src", "tests"]
files = ["src", "tests", "scripts"]
explicit_package_bases = true

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = [
    "docker: needs a running Docker daemon",
    "internet: needs outbound internet through the proxy",
]
```

### `.github/workflows/ci.yml`

```yaml
name: ci
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v7.0.1
      - uses: actions/setup-python@v7.1.0
        with:
          python-version-file: .python-version
      - run: python -m venv .venv && .venv/bin/pip install -e '.[dev]'
      - run: .venv/bin/mypy
      - run: .venv/bin/ruff check . && .venv/bin/ruff format --check .
      - run: .venv/bin/python scripts/check_interfaces.py
      - run: .venv/bin/pytest -q
```
