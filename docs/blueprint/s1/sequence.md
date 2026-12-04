# Construction sequence (Slice 1)

## Units

| Unit | Title | Owns (see `structure.md`) | Blocked by |
|---|---|---|---|
| 01 | Foundation | root config, CI, `scripts/`, `src/bench/{__init__,model,errors}.py`, creates every module stub at its target path (the module's Unit owns it afterwards), all of `tests/` | none |
| 02 | Config and secrets | `src/bench/config.py` | 01 |
| 03 | Catalog and smoke Probe | `src/bench/catalog.py`, `catalog/probes/smoke-edit/**` | 01 |
| 04 | Sandbox and harness image | `src/bench/sandbox.py`, `docker/harness/Dockerfile` | 01, 05 |
| 05 | Egress proxy addon and collector config | `src/bench/telemetry.py`, `docker/proxy/addon.py`, `docker/collector/config.yaml` | 01 |
| 06 | omp Adapter | `src/bench/adapters/{__init__,omp}.py`, `docker/harness/omp-config.yml` | 01 |
| 07 | Report | `src/bench/report.py` | 01 |
| 08 | Run executor | `src/bench/executor.py` | 02, 03, 04, 05, 07 |
| 09 | Assembly: scheduler and CLI | `src/bench/{scheduler,cli,__main__}.py` | 06, 08 |

Unit 04 waits for 05 because the sandbox's Docker rows start the proxy and collector from Unit 05's files.

## Concurrency

- Wave 1: 01.
- Wave 2: 02, 03, 05, 06, 07 (at most 4 Foremen at once; 07 starts when one frees).
- Wave 3: 04.
- Wave 4: 08.
- Wave 5: 09.

No two Units in one wave own the same file.

## Seams

Every id range and class list lives here once. Drafters copy from this table.

| Seam | Drafter | `interfaces/` paths | Row prefix and range | Stories | Fixtures read | Fixtures authored | Shared types imported |
|---|---|---|---|---|---|---|---|
| config | DraftConfigCatalog | `bench/config.py` | `CFG-01`..`CFG-20` | 42 | none | none | `errors.MissingSecretError`, `errors.ConfigError` |
| catalog | DraftConfigCatalog | `bench/catalog.py` | `CAT-01`..`CAT-34` | 70, 71 | `tests/fixtures/catalog/**`, `tests/fixtures/catalog-bad/**` | `tests/fixtures/catalog/probes/edit-ok/**`, `tests/fixtures/catalog/probes/slow/**`, `tests/fixtures/catalog-bad/**` | `model.ProbeSpec`, `errors.CatalogError` |
| telemetry | DraftTelemetryOmp | `bench/telemetry.py` | `TEL-01`..`TEL-18` | 62 | `tests/fixtures/telemetry/*.jsonl` | none (all four exist) | `model.Headline`, `errors.BenchError` |
| omp | DraftTelemetryOmp | `bench/adapters/__init__.py`, `bench/adapters/omp.py` | `OMP-01`..`OMP-29` | 36 | `tests/fixtures/omp/*.jsonl` | none (all three exist) | `model.Adapter`, `HarnessContext`, `HarnessInvocation`, `HarnessOutcome`, `Mount`, `errors.AdapterError` |
| sandbox | DraftSandboxExecutor | `bench/sandbox.py` | `SBX-01`..`SBX-37` | 15, 37, 42, 62 | `tests/fixtures/catalog/probes/edit-ok/**` | none | `model.ExecResult`, `HarnessContext`, `HarnessInvocation`, `ProbeSpec`, `errors.SandboxError` |
| executor | DraftSandboxExecutor | `bench/executor.py` | `EXE-01`..`EXE-18` | 15, 25, 42, 71, 72 | `tests/fixtures/catalog/probes/**` | none | `model.*`, `errors.BenchError`, `config.check_secrets` |
| report | DraftReportCli | `bench/report.py` | `REP-01`..`REP-20` | 66 | none | none | `model.RunRecord`, `SuiteResult`, `Headline`, `Verdict`, `Flag`, `SubjectKind` |
| cli | DraftReportCli | `bench/scheduler.py`, `bench/cli.py`, `bench/__main__.py` | `CLI-01`..`CLI-33` | 1, 4, 66 | `tests/fixtures/catalog/**` | none | `model.*`, `errors.BenchError` |
| sheets | Lead (Amendment Q#33) | none | `SHT-01`..`SHT-03` | 36, 37, 62, 70 | the Sheets in `tests/` | none | none |
| interfaces | Lead (Amendment Q#33) | none | `INT-01`..`INT-01` | none | `interfaces/**` | none | none |
| errors | Lead (retro #35) | none | `MAP-01`..`MAP-03` | none | `tests/fixtures/catalog/**` | none | `errors.*`, `model.*`, `tests/fakes/fake_adapter.py` |
| acceptance | Lead | none | `A01`..`A19`, `M01`..`M07` | all 12 | `tests/fixtures/catalog/**` | none | none |

Shared test helpers (`tests/conftest.py`, `tests/fakes/fake_adapter.py`) are fixed by `interfaces/tests/` and `conventions.md`; every seam may use them. Module-private helpers follow `conventions.md`, Tests.

Docker-marked rows (sandbox, executor, some cli and acceptance rows) use `FakeAdapter` and the test catalog; none uses omp, a model, or a credential.
