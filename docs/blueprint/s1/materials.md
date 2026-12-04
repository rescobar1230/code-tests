# Materials (Slice 1)

## Runtime and language

- Python 3.14, pinned in `.python-version`. Host has 3.14.4. Standard library only at runtime (`dependencies = []`).
- Docker Engine 29.10 on the host, driven through the `docker` CLI via `subprocess`. No Docker SDK.
- Git 2.53 on the host.

## Dev tools (exact pins, `pyproject.toml` `[project.optional-dependencies] dev`)

| Tool | Version |
|---|---|
| pytest | 9.2.0 |
| ruff | 0.17.6 |
| mypy | 2.4.1 |
| setuptools (build backend) | 84.2.1 |

## Container images (pinned by tag and digest)

| Role | Image |
|---|---|
| Egress proxy | `mitmproxy/mitmproxy:12.3.1@sha256:2711066c855659b5af8b1dbb84494ed3eff69b42ece439c60b4fe09a2db829d4` |
| Telemetry collector | `otel/opentelemetry-collector-contrib:0.166.0@sha256:3e18fe04181de50bdd72e23ad4a4d6214b54351e63d496f1c58127cc4541ad7f` |
| Harness and Check base | `debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0` |

The bench builds one local image, `bench-harness:s1`, from `docker/harness/Dockerfile` on that base. It adds `ca-certificates`, `git`, `curl`, `jq`, `python3`, `bash`, and a user `bench` with uid and gid 1000. It contains no Harness binary and no secret.

## Harness binaries (host, mounted read-only per Run)

| Item | Host path | Container path |
|---|---|---|
| omp | `readlink -f ~/.omp/bin/omp` (omp 19.4.0) | `/usr/local/bin/omp` |
| Claude Code CLI | `readlink -f ~/.local/bin/claude` (2.1.312) | `/usr/local/bin/claude` |
| claude-code omp extension | `~/.omp/agent/extensions/claude-code` | `/home/bench/.omp/agent/extensions/claude-code` |
| omp config | `docker/harness/omp-config.yml` | `/home/bench/.omp/agent/config.yml` |

Host paths are resolved at Run start by the omp Adapter. A missing path raises `AdapterError` naming it.

## Commands

| Purpose | Command |
|---|---|
| install | `"python$(cat .python-version)" -m venv .venv && .venv/bin/pip install -e '.[dev]'` |
| typecheck | `.venv/bin/mypy` (paths and strictness come from `[tool.mypy]` in `pyproject.toml`) |
| lint | `.venv/bin/ruff check . && .venv/bin/ruff format --check .` |
| interfaces | `.venv/bin/python scripts/check_interfaces.py` |
| test (all) | `BENCH_DOCKER_TESTS=1 .venv/bin/pytest -q` |
| test (no Docker) | `.venv/bin/pytest -q -m "not docker"` |
| single test file | `.venv/bin/pytest -q <path>` |
| red-state check (Unit 01 only) | `BENCH_DOCKER_TESTS=1 .venv/bin/pytest --collect-only -q` lists every id; `BENCH_DOCKER_TESTS=1 BENCH_INTERNET_TESTS=1 .venv/bin/pytest -q --tb=no` shows every one failing |
| harness image | `docker build -t bench-harness:s1 docker/harness` |
| run the bench | `.venv/bin/bench run --probe <id>` |

`scripts/check_interfaces.py` compares, for every `.py` under `docs/blueprint/s1/interfaces/`, the module's public names, class fields, function signatures, and docstrings (via `ast`) with its counterpart under `src/` or `tests/`, and exits 1 listing each drift.

CI runs every command except Docker-marked tests' Docker dependency: GitHub's `ubuntu-24.04` runner has Docker, so Docker tests run there too, but they skip when `BENCH_DOCKER_TESTS` is unset. CI leaves it unset in Slice 1 (no Harness binaries or credentials on runners).

## Credentials manifest

| Name | Used by | Where | How to obtain |
|---|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | omp Adapter (model access through the Claude Code CLI) | Host environment of the `bench` process; passed by name into the Harness container only | Run `claude setup-token` on the host, then store the printed token in your secret store and export it |

No other secret is read in Slice 1. Secrets are never written to disk by the bench, never placed in `run.json`, and never passed to the proxy, collector, or Check containers.

## Fixtures manifest

| Repo path | Source | Kind |
|---|---|---|
| `tests/fixtures/omp/success.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/omp/success.jsonl` | derived: real omp 19.4.0 `--mode json` stdout, `message_update`/`tool_execution_update` events and custom notices removed |
| `tests/fixtures/omp/api-error.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/omp/api-error.jsonl` | derived: real stdout of a Run whose model calls all failed with 502 |
| `tests/fixtures/omp/no-api-key.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/omp/no-api-key.jsonl` | real: stdout when omp exits before any turn |
| `tests/fixtures/telemetry/run-ok.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/telemetry/run-ok.jsonl` | derived: real collector output (omp spans plus egress log records); metrics stripped, one error string redacted |
| `tests/fixtures/telemetry/spans-only.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/telemetry/spans-only.jsonl` | derived from `run-ok.jsonl`: spans only |
| `tests/fixtures/telemetry/empty.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/telemetry/empty.jsonl` | hand-made: empty file |
| `tests/fixtures/telemetry/corrupt-line.jsonl` | `docs/blueprint/s1/fixtures/tests/fixtures/telemetry/corrupt-line.jsonl` | hand-made: one valid line, one non-JSON line |
| `tests/fixtures/catalog/**` | `docs/blueprint/s1/fixtures/tests/fixtures/catalog/**` | hand-made by the catalog Drafter |
| `tests/fixtures/catalog-bad/**` | `docs/blueprint/s1/fixtures/tests/fixtures/catalog-bad/**` | hand-made by the catalog Drafter |

No fixture holds a secret or personal data. The omp fixtures contain host temp paths and session ids only.
