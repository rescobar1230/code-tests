# Conventions (Slice 1)

Profile `python-cli` applies. The rules below restate it where a reviewer checks against it and add the project's own rules.

## Naming

- Modules and functions `snake_case`, classes `PascalCase`, constants `UPPER_SNAKE`.
- Domain terms follow `GLOSSARY.md`: Harness, Probe, Check, Run, Suite, Run Metrics, Adapter. Never "test" for a Probe, "agent" for a Harness, or "trial" for a Run.

## Types

- Full annotations on every function; mypy strict with `disallow_any_explicit`; no explicit `Any`.
- Cross-module value types live in `bench.model` only. A module may define private helper types.
- JSON parsed from disk is narrowed with `isinstance` checks into `object`-typed values; no `cast` to a concrete type without a preceding check.

## Errors

- Every exception class lives in `bench.errors`. Raise the most specific one.
- `bench.cli.main` catches `BenchError`, writes `bench: <message>` plus newline to `err`, and returns 1. No other module catches `BenchError`.
- An error message names the failing thing (Probe id, path, variable name, Docker command verb) and never contains a secret value.
- No `OSError` leaves a public `bench.*` function. Each one is mapped, where it is raised, to the most specific `BenchError` subclass (`CatalogError`, `SandboxError`, `TelemetryError`, `ReportError`), and the message names the path, or the Docker verb when `docker` itself fails. A missing file that a docstring defines as a normal outcome (no telemetry file, no `probes/` directory) is not an error. In `bench.cli`, the stdout failure modes are mapped too: a failing buffered write, a failing unbuffered write, and the interpreter's shutdown flush; each yields one `bench: <message>` line on stderr and exit 1, never a traceback. A failing write to stderr stays out of scope (#32). `tests/test_error_mapping.py` (`tests/errors.md`, rows `MAP-*`) checks the rule: it makes each mapped call raise `PermissionError` and expects the subclass.
- `subprocess` failures inside `bench.sandbox` become `SandboxError` whose message holds the docker verb and the first non-empty stderr line (Docker's own error; later lines are usage hints).
- The Check container runs with `--network none`.

## Processes and Docker

- In `src/`, Docker is driven only from `bench.sandbox`. Every Docker call, in `src/` or `tests/`, goes through `subprocess.run` with an argument list, never `shell=True`.
- Every `subprocess.run` passes `check=False`, `capture_output=True`, `text=True`, `encoding="utf-8"`, `errors="replace"`, and an explicit `timeout`. This holds for `src/` and every test except the `sub` rows of `tests/cli.md`.
- The `sub` rows of `tests/cli.md` compare bytes and are exempt from the rule above: they call `subprocess.run` as that Sheet's Literals fix it (`check=False` and an explicit `timeout`, no `text`, `encoding`, or `errors`).
- A secret is passed to `docker run` as `-e NAME` with the value only in the child process environment (`env=`), never in `argv`.
- Every resource a Run creates carries the label `bench.run=<suite_id>/<run_id>` and is named `bench-<suite_id>-<run_id>` (network) or `bench-<suite_id>-<run_id>-<role>` (container; role `collector`, `proxy`, `harness`, or `check`).
- Harness, Check, and collector containers run as the host uid and gid (`--user <os.getuid()>:<os.getgid()>`). The proxy container runs with its image's default user: its entrypoint switches to the owner of the mounted CA directory, which the sandbox creates as the host user.

## Configuration and environment

- Only `bench.config` and `bench.cli` read `os.environ`; everything else receives an `environ: Mapping[str, str]` argument.
- Only `bench.cli` calls `datetime.now`; everything else receives `now: Callable[[], datetime]`. Timestamps are UTC ISO 8601 with seconds precision and a `Z` suffix (`2026-12-01T18:00:00Z`).
- Paths are `pathlib.Path`; containers' paths are `str` constants in `bench.sandbox`.

## Output

- No logging framework. `bench run` writes the report to stdout and errors to stderr. Progress lines, one per Run start and end, go to stderr as `bench: <run_id> started` and `bench: <run_id> <verdict>`.
- `run.json` and `report.md` are UTF-8 with a trailing newline. Captured process output (`harness.stdout`, `harness.stderr`, `check.log`) is written verbatim, possibly empty.
- I/O policy (CLI): read and write UTF-8 regardless of locale. Read failures: a `probe.toml` that cannot be read raises `CatalogError` `probe <id>: cannot read probe.toml: <reason>`; one that is not UTF-8 raises `CatalogError` `probe <id>: probe.toml is not UTF-8`; both → one `bench: <message>` error line on stderr, after any progress lines, exit 1. Telemetry content is never a read failure: undecodable or invalid lines are skipped and a missing file yields zero counts (`bench.telemetry.headline`). A write failure to stdout (closed pipe, full disk), whatever stdout's buffering, raises `BenchError` → one `bench: <message>` error line on stderr, after any progress lines, and exit 1; a closed pipe never prints a traceback at shutdown. A write failure to stderr is out of scope for Slice 1: no exit code or output is fixed for it. Acceptance subprocesses run with `LC_ALL=C.UTF-8`.

## Tests

- Tests in `tests/`, one `test_<module>.py` per module, `tests/acceptance/` for end-to-end rows. Each test function's name starts with its row id lowercased with `-` as `_`: row `CAT-03` → `test_cat_03_<words>`.
- Tests that need Docker carry `@pytest.mark.docker` and skip, via `tests/conftest.py`, unless `BENCH_DOCKER_TESTS=1`. They also need `bench-harness:s1` built; `conftest.py` builds it once per session through `bench.sandbox.ensure_harness_image`.
- Shared helpers live in `tests/conftest.py` and `tests/fakes/`. `FakeAdapter` is a test helper: Unit 01 writes its full body, not a stub.
- A helper used by one test module only is private to it: a `_`-prefixed name defined in that module (for example `_docker_raw`, `_docker`, `_ps`, `_nets` in `tests/test_sandbox.py`; `_ps`, `_nets`, `_docker` in `tests/test_executor.py`; `_docker` in `tests/acceptance/test_probe_run.py`). Modules never import each other's private helpers.
- Tests that need outbound internet also carry `@pytest.mark.internet` and skip unless `BENCH_INTERNET_TESTS=1`. CI sets neither gate in Slice 1.
- Tests never call a real model, never need `CLAUDE_CODE_OAUTH_TOKEN`, and never touch `~/.omp` or `~/.claude`. The omp Adapter is tested with a fake `host_home` built in `tmp_path`.

## Prior art attribution

Copied code carries `# Adapted from <url> (<licence>), <author>` on the line above it; GitHub URLs pinned to a commit SHA, Stack Overflow URLs to the answer id.
