# Blueprint s1: Walking skeleton: one Probe Run on omp

- **Spec:** rescobar1230/code-tests#1
- **Slice plan:** `docs/blueprint/slice-plan.md`, issue #2
- **Blueprint issue:** #3
- **Mode:** Greenfield. No Reference source.
- **SOFA:** in use (read-only, pattern-only). The project is not commercial.
- **Profile:** `python-cli` (`/home/rigo/.omp/agent/blueprint-defaults.md`).

## Stories in this Slice

1, 4, 15, 25, 36, 37, 42, 62, 66, 70, 71, 72.

Partial stories: 1 (Tiers, Tasks, repeats, Faults, concurrency flags), 42 (GitHub, SOFA, Oracle credentials), and 66 (`infra`, Contamination, secret-leak flags, Fault status) are met only in their Slice 1 parts; the rest is scheduled in Slices 2, 4, 5 and 7 (`docs/blueprint/slice-plan.md`). Story 71's "each Probe capped at 10 minutes" is the Harness cap (`cap_seconds` ≤ 600); the Check has its own cap, `CHECK_CAP_SECONDS = 120`.

## Sheets

- `index.md` (this file)
- `structure.md`: file tree and owners
- `materials.md`: versions, commands, credentials manifest, fixtures manifest
- `conventions.md`: rules a reviewer checks against
- `sequence.md`: Units, blocking edges, concurrency, seam contract
- `interfaces/`: public stubs, one tree mirroring `src/`
- `tests/<seam>.md`: test tables per seam (including `tests/sheets.md` and `tests/interfaces.md`); `tests/acceptance.md`
- `prior-art/<seam>.md`: Prior art per seam
- `fixtures/`: hand-made fixtures, copied into place by Unit 01

## Units

| Unit | Title |
|---|---|
| 01 | Foundation |
| 02 | Config and secrets |
| 03 | Catalog and smoke Probe |
| 04 | Sandbox and harness image |
| 05 | Egress proxy addon and collector config |
| 06 | omp Adapter |
| 07 | Report |
| 08 | Run executor |
| 09 | Assembly: scheduler and CLI |

## Approval

Approved by the user on 2026-12-02 (issue #3, label `blueprint:approved`). Approval confirms every seam in `tests/` as user-confirmed.

## Amendment log

- **2026-12-02, Q#21, Option 2** (user answer on #21). `conventions.md`, Processes and Docker: the `subprocess.run` keyword rule holds for `src/` and every test except the `sub` rows of `tests/cli.md`, which compare bytes; the Docker-only-from-`bench.sandbox` rule is scoped to `src/`. `conventions.md`, Tests: module-private test helpers are allowed; shared helpers stay in `tests/conftest.py` and `tests/fakes/`. `tests/cli.md` Literals: `sub` call literal states `check=False` and the redirect form. `tests/acceptance.md` A04: adds a direct check that the second Run's worktree has no `answer.txt` when its Harness `invocation` is built. `structure.md` and `sequence.md` aligned. Work orders unchanged.
- **2026-12-02, Q#23, Option 1** (user answer on #23). Confirms the Q#21 narrowing in `conventions.md`, Processes and Docker: the Docker-only-from-`bench.sandbox` rule applies to `src/`; tests may call `docker` directly, through `subprocess.run` with an argument list, to observe state. `conventions.md`, Tests: the private-helper example now names each module's actual helpers. Work orders unchanged.
- **2026-12-02, Q#25, Option 1** (user answer on #25). `tests/sandbox.md`, Unit 05 files: the verbatim `docker/collector/config.yaml` gains a `metrics` pipeline (`receivers: [otlp]`, `exporters: [file]`) between `traces` and `logs`, so omp's OTLP metrics reach `telemetry.jsonl` (Story 62). No test row changes; `telemetry.headline` already ignores metrics. `structure.md` aligned. `interfaces/` and Work orders unchanged.
- **2026-12-02, Q#27, Option 1** (user answer on #27). `tests/acceptance.md` A19 now matches CLI-22: `main` returns 1; the last line of `err` is `bench: cannot write to stdout: Broken pipe`; every line of `err` starts `bench: `; `err` does not contain `Traceback`. The progress lines that `conventions.md` Output requires may precede the error line. `tests/acceptance/test_probe_run.py`: `test_a19_broken_stdout_returns_one_error_line` renamed `test_a19_broken_stdout_ends_err_with_broken_pipe_line` and asserts the amended row. `interfaces/` and Work orders unchanged.
- **2026-12-03, Q#28, Option 2** (user answer on #28). `interfaces/bench/cli.py` `main`: the stdout write-failure rule holds whatever `out`'s buffering, including help and usage text the parser writes; `main` records the first `OSError` itself because `argparse` drops it. `tests/cli.md` CLI-30 (`-u`, closed pipe) and CLI-31 (`-u`, `/dev/full`). Work order 09 and #20 ranges updated.
- **2026-12-03, Q#29, Option 2** (user answer on #29). `interfaces/bench/catalog.py`: existence is decided by `stat`; any other `OSError` raises `CatalogError` `<path>: cannot read: <reason>` (`load_probe` prefixes `probe <id>: `). `tests/catalog.md` CAT-33 (`probes/` mode 000) and CAT-34 (catalog dir mode 000); `tests/cli.md` CLI-32 (`sub`, one line, no traceback). Work orders 03, 09 and #14, #20 ranges updated.
- **2026-12-03, Q#30, Option 1** (user answer on #30). `interfaces/bench/sandbox.py` `Sandbox.__enter__` creates `run_dir` first with `exist_ok=False`; an existing Run directory raises `SandboxError` `create <run_dir>: [Errno 17] File exists: ...` before any container. `tests/sandbox.md` SBX-31, SBX-32; `tests/cli.md` CLI-33. Work orders 04, 09 and #15, #20 ranges updated.
- **2026-12-03, Q#31, Option 1** (user answer on #31). `interfaces/bench/sandbox.py` `seed_worktree`: `OSError` while copying raises `SandboxError` `copy <fixture_dir>: <error>`. `interfaces/bench/telemetry.py` `headline`: an `OSError` other than `FileNotFoundError` raises `BenchError` `<telemetry_file>: cannot read: <reason>`; `interfaces/bench/executor.py` `execute_run` propagates it without writing `run.json`. `tests/sandbox.md` SBX-30, `tests/telemetry.md` TEL-18. Work orders 04, 05 and #15, #16 ranges updated.
- **2026-12-03, Q#32, Option 1** (user answer on #32). Text-only errata: `structure.md` Module boundaries match the shipped imports; `sequence.md` executor row imports `config.check_secrets`; `conventions.md` Output and `interfaces/bench/errors.py` say "one `bench: <message>` error line, after any progress lines"; a stderr write failure is out of scope for Slice 1 (`conventions.md` Output, `interfaces/bench/cli.py` `main`); story 71's cap and the partial stories are stated under Stories in this Slice. No row changes.
- **2026-12-03, Q#33, Option 2** (user answer on #33). New rows pin behaviour proved only by probes: `tests/config.md` CFG-20 (`repo_root` without `pyproject.toml`; docstring states the message), `tests/report.md` REP-20 (`write_suite_report` failure; docstring states the message), new `tests/sheets.md` SHT-01 (verbatim files equal their Sheet blocks), new `tests/interfaces.md` INT-01 (`check_interfaces.py` exits 1 on drift); the two Docker-bound items are manual rows `tests/acceptance.md` M06 (smoke Probe `check.sh`) and M07 (OTLP metrics reach `telemetry.jsonl`). Unwritable `run_dir` is SBX-31 (Q#30). `structure.md`, `sequence.md` Seams, Work orders 01, 02, 07 and #12, #13, #18 aligned.
- **2026-12-03, Q#30 follow-up** (Amendment code review c2, within the #30 answer). `interfaces/bench/sandbox.py` `Sandbox.__enter__`: a refused `run_dir` touches no container or network, because resources labelled with the same `run_id` belong to the earlier Suite (story 15). `tests/sandbox.md` SBX-33. `interfaces/bench/catalog.py` `load_probe`: the `fixture/` and `check/` cannot-read cases sit at the `missing fixture/`/`missing check/` positions, matching the shipped order; no row change. Work order 04 and #15 ranges updated.
- **2026-12-03, retro #34** (Slice 1 retro addendum item 1; user approved filing and fixing). Containers and networks are labelled `bench.run=<suite_id>/<run_id>` and named `bench-<suite_id>-<run_id>[-collector|-proxy|-harness|-check]`; cleanup filters on the full label. `interfaces/bench/sandbox.py` `Sandbox(suite_id, run_id, paths, assets_dir)`; `executor.execute_run` passes `spec.suite_id`. `tests/sandbox.md` SBX-34 (offline: every labelled, named or filtered argv carries the Suite id); name filters in SBX-06/07/14/17/19/24/33 and `tests/executor.md` EXE-05 include the Suite id. `conventions.md` label line aligned.
- **2026-12-03, retro #41** (manual row M07). `Sandbox.__enter__` waits until the collector logs `Everything is ready` (stdout or stderr of `docker logs`, at most `COLLECTOR_WAIT_SECONDS` = 30) before creating the proxy; timeout raises `SandboxError` `docker logs: <collector> not ready within 30s`. `tests/sandbox.md` SBX-35, SBX-36 (offline), SBX-37 (Docker).
- **2026-12-03, retro #36** (retro addendum item 3). `interfaces/bench/errors.py` gains `TelemetryError` and `ReportError`. `telemetry.headline` raises `TelemetryError`; `bench.report` raises `ReportError` for record and Suite report I/O and malformed records; `execute_run` raises `ReportError` when captured output cannot be written. `tests/telemetry.md` TEL-18, `tests/report.md` REP-08..REP-15 and REP-20 name the subclass. CLI output unchanged.
- **2026-12-03, retro #35** (retro item 1). `conventions.md` Errors: no `OSError` leaves a public `bench.*` function; it maps to the most specific `BenchError` subclass naming the path or Docker verb. New `tests/errors.md` MAP-01 (library entry points), MAP-02 (`cli.main`), MAP-03 (`cli.entry` shutdown flush).
- **2026-12-03, retro #37** (retro addendum item 2). `structure.md` Module boundaries is one `| Module | Imports |` table of the shipped `bench.*` edges; `tests/sheets.md` SHT-02 (edges equal the table, `TYPE_CHECKING` and function-body imports included) and SHT-03 (acyclic).
- **2026-12-03, retro #38, #40** (retro item 10; manual checks). `pyproject.toml` `[tool.mypy]`: `files = ["src", "tests", "scripts"]`, `mypy_path = ["src", "tests"]`, `explicit_package_bases = true`; CI and `materials.md` run bare `.venv/bin/mypy`; `structure.md` aligned. `tests/acceptance.md`: M07 retries the POST up to 20 × 0.5 s; new M08 checks that model calls (`POST /v1/messages` 200) reach `egress.jsonl`.
