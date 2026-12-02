# Prior art: executor

| Function | Source | Author | Licence | Use | Traced against |
|---|---|---|---|---|---|
| `execute_run` | https://github.com/zorba-processor/zorba/blob/e2861e09923a7bbb7c7f23ca3833beaf98e08a42/bench/agents/harness.py#L717-L753 | zorba-processor | Apache-2.0 | pattern-only (shape: timed container run, `TimeoutExpired` → exit code `None` and a "timed out after N s" error, container removed in `finally`, outcome derived after). The cap itself lives in `Sandbox.run_harness`, so nothing here is copied. | EXE-01, EXE-08, EXE-10, EXE-11 |

## `execute_run`

Approach (no text copied): the reference runs the agent container under a `subprocess` timeout; on `TimeoutExpired` it keeps the partial stdout, sets the exit code to `None` and the error to `run timed out after <n> s`, and always removes the container in a `finally`; afterwards it derives the outcome from the captured stream and maps `code is None` to a timeout stop reason.

Mapping to this stub:

1. Check `adapter.required_secrets` against `environ` first (unset or empty → `MissingSecretError(name)`), before `now()` and before touching `spec.run_dir` (EXE-12, EXE-13).
2. `started_at = now()`; `with Sandbox(spec.run_id, RunPaths.under(spec.run_dir), assets_dir) as sb:` seed, `run_harness`, write `harness.stdout`/`harness.stderr`, `run_check`, write `check.log`.
3. After the `with` (collector flushed): `ended_at = now()`; `telemetry.headline(paths.telemetry_file, wall)`; build `RunRecord`; `report.write_record`.
4. On `ExecResult.timed_out`: `harness_exit_code=None`, `harness_error=f"timeout after {cap} s"`, `flags=(Flag.TIMEOUT,)`, verdict `fail` regardless of the Check (EXE-10, EXE-11).

Timestamp formatting: `datetime.strftime("%Y-%m-%dT%H:%M:%SZ")` after `astimezone(UTC)` (stdlib; conventions timestamp rule).

## Queries

| Source | Query | Hits |
|---|---|---|
| SOFA | `run agent in container then run grader record result json`, tag `python`, `min_trust_score=60` / `=1` | 0 / 1, unrelated (`09645905-31ee-428a-92df-6f78aac82ff6`, Inspect AI provider TIL, score 15) |
| GitHub code | `execute_run docker run check verdict "run.json"` | 0 |
| GitHub code | `"docker", "network", "create", "--internal"` (shared with sandbox) | 10; zorba `harness.py` holds the timed-run pattern used here (Apache-2.0, 41 stars, not a fork, pushed 2026-11-24) |
| Stack Overflow | `docker run subprocess timeout container keeps running` [python], accepted (shared with sandbox) | 0 |
