# Acceptance tests (Slice 1)

Automated rows live in `tests/acceptance/test_probe_run.py`. They invoke the installed console script as a subprocess (`.venv/bin/bench`) with `LC_ALL=C.UTF-8`, except where a row says it calls `bench.cli.main` in-process with injected `adapters` (the console script always uses `default_adapters`, and no automated row may use omp).

Environment for every automated row unless stated: `BENCH_CATALOG_DIR=tests/fixtures/catalog`, `BENCH_RUNS_DIR=<tmp>/runs`, `BENCH_DOCKER_TESTS=1`, the `harness_image` fixture used. In-process rows inject `adapters={"fake": FakeAdapter("edit")}` and pass `--harness fake`.

| Id | Story | Steps | Expected | Marks |
|---|---|---|---|---|
| A01 | 1, 4 | In-process `main(["run", "--probes", "--harness", "fake"], env, out, err, adapters)` | Returns 0. One Suite dir under `runs/`. It holds `edit-ok-r1/run.json` and `slow-r1/run.json` and `report.md`. | docker |
| A02 | 4, 70 | In-process `main(["run", "--probe", "edit-ok", "--harness", "fake"], …)` | Returns 0. Exactly one Run dir `edit-ok-r1`. Its `run.json` has `"kind": "probe"`, `"subject_id": "edit-ok"`, `"harness": "fake"`. | docker |
| A03 | 15 | After A02, compare the Probe's `fixture/` dir with the Run's `worktree/` | Source `fixture/` unchanged (byte-identical before and after). `worktree/answer.txt` exists. | docker |
| A04 | 15 | Run A02 twice with two different `BENCH_RUNS_DIR`. The second Run injects `adapters={"fake": W}`, where `W` is a module-private wrapper in `tests/acceptance/test_probe_run.py` that delegates `name`, `required_secrets`, `invocation`, and `outcome` to `FakeAdapter("edit")` and, when `invocation` is called, records `sorted(os.listdir(<the second BENCH_RUNS_DIR's only Run dir>/"worktree"))` | The second Run's worktree does not contain the first Run's `answer.txt` before its Harness starts: the listing `W` recorded at `invocation` is exactly `["README.md"]` (the seeded fixture, no `answer.txt`; `execute_run` seeds the worktree before it calls `adapter.invocation`). Both Runs' `run.json` say `"verdict": "pass"`, and each worktree's `answer.txt` was written by its own Run (mtime later than that Run's `started_at`). | docker |
| A05 | 25, 72 | Run A02 | `run.json` `"verdict": "pass"`, `"check_exit_code": 0`, `"flags": []`. `check.log` exists in the Run dir. | docker |
| A06 | 25, 72 | In-process with `FakeAdapter("fail")`, `--probe edit-ok` | `run.json` `"verdict": "fail"`, `"harness_exit_code": 3`, `"check_exit_code"` non-zero. Exit code of `main` is 0. | docker |
| A07 | 71 | In-process with `FakeAdapter("sleep")`, `--probe slow` (cap 3 s) | `main` returns within 60 s. `run.json` `"verdict": "fail"`, `"flags": ["timeout"]`, `check_exit_code` not null (the Check still ran). | docker |
| A08 | 37 | Run A02 | `<run>/telemetry/egress.jsonl` has at least one line; each line is a JSON object with keys `ts`, `method`, `url`, `status`. | docker |
| A09 | 62 | Run A02 | `<run>/telemetry/telemetry.jsonl` exists and is the collector's only output file. `run.json` `headline.tokens_total` = `FAKE_INPUT_TOKENS + FAKE_OUTPUT_TOKENS` = 1234 and `headline.egress_requests` ≥ 1. | docker |
| A10 | 42 | In-process with `FakeAdapter("edit", witness_secret="BENCH_WITNESS")`, env has `BENCH_WITNESS=s3cr3t-witness` | `worktree/secret-seen` reads `yes`. The string `s3cr3t-witness` occurs in no file under the Suite dir. `docker inspect` is not needed: the Run left no container (A12). | docker |
| A11 | 42 | Same as A10 but `BENCH_WITNESS` unset | `main` returns 1; stderr is exactly one line starting `bench: missing secret BENCH_WITNESS`. No Run dir has a `run.json`. No container or network labelled `bench.run` exists. | docker |
| A12 | 15 | After A01 | `docker ps -a --filter label=bench.run` and `docker network ls --filter label=bench.run` list nothing. | docker |
| A13 | 66 | After A01 | stdout equals the content of `report.md` followed by `report: <abs path of report.md>` and a newline. `report.md` has one table row per Run (2 rows) with Verdict `pass` for `edit-ok-r1`. | docker |
| A14 | 66 | After A07 | The report row for `slow-r1` shows Verdict `fail` and Flags `timeout`. | docker |
| A15 | 1 | Subprocess `.venv/bin/bench run` with no selector | Exit 2; stderr contains `usage:`. | |
| A16 | 1, 4 | Subprocess `.venv/bin/bench run --probe no-such-probe` | Exit 1; stderr is one line starting `bench: ` and containing `no-such-probe`. | |
| A17 | 36 | Subprocess `.venv/bin/bench run --probe edit-ok --harness nope` | Exit 1; stderr one line starting `bench: ` containing `nope`. | |
| A18 | 42 | Subprocess `.venv/bin/bench run --probe edit-ok` with `CLAUDE_CODE_OAUTH_TOKEN` removed from the environment | Exit 1; stderr one line `bench: missing secret CLAUDE_CODE_OAUTH_TOKEN: export it from your secret store`. No container labelled `bench.run` exists. | docker |
| A19 | 1 | In-process `main(["run", "--probe", "edit-ok", "--harness", "fake"], …)` with `out` a text stream whose `write` raises `BrokenPipeError` | `main` returns 1; last line of `err` is `bench: cannot write to stdout: Broken pipe`; every line of `err` starts `bench: `; `err` does not contain `Traceback`. | docker |

## Manual rows

These need the real omp, a real model, and `CLAUDE_CODE_OAUTH_TOKEN`, except M06 and M07, which need only Docker and the repository. They are not part of any Unit's done criteria (PROTOCOL §15).

| Id | Story | Steps | Expected |
|---|---|---|---|
| M01 | 1, 36, 70 | 1. `export CLAUDE_CODE_OAUTH_TOKEN=…` from your secret store. 2. `docker build -t bench-harness:s1 docker/harness`. 3. `.venv/bin/bench run --probe smoke-edit`. | Exit 0. Report shows one row `smoke-edit-r1`, Harness `omp`, Verdict `pass`. |
| M02 | 62 | 1. Complete M01. 2. Run `jq -r '.resourceSpans[]?.scopeSpans[]?.spans[]?.name' runs/<suite>/smoke-edit-r1/telemetry/telemetry.jsonl \| sort -u` | Lists at least `invoke_agent` and one `chat claude-…` span. `run.json` `headline.tokens_total` > 0. |
| M03 | 37 | 1. Complete M01. 2. Run `jq -r .url runs/<suite>/smoke-edit-r1/telemetry/egress.jsonl \| sed -E 's#(https?://[^/]+).*#\1#' \| sort -u` | Includes `https://api.anthropic.com`. |
| M04 | 42 | 1. Complete M01. 2. Run `grep -rF "$CLAUDE_CODE_OAUTH_TOKEN" runs/<suite>` | No match. |
| M05 | 15 | 1. Complete M01. 2. Run `docker ps -a --filter label=bench.run` | Empty. |
| M06 | 70 | Run from the repository root. 1. `docker build -t bench-harness:s1 docker/harness`. 2. `d=$(mktemp -d); cp -R catalog/probes/smoke-edit/fixture/. "$d"/; printf 'goodbye world\n' > "$d/greeting.txt"`. 3. `docker run --rm --network none --user "$(id -u):$(id -g)" --mount type=bind,source="$d",target=/work,readonly --mount type=bind,source="$PWD/catalog/probes/smoke-edit/check",target=/check,readonly --workdir /check bench-harness:s1 bash check.sh; echo "rc=$?"`. 4. `printf 'hello world\n' > "$d/greeting.txt"` and repeat step 3. | Step 3 prints only `rc=0`. Step 4 prints `greeting.txt mismatch` then `rc=1`. |
| M07 | 62 | Run from the repository root. 1. `o=$(mktemp -d); img=$(.venv/bin/python -c 'import bench.sandbox as s; print(s.COLLECTOR_IMAGE)')`. 2. `docker run --detach --name bench-m07-collector --user "$(id -u):$(id -g)" --publish 127.0.0.1:14318:4318 --mount type=bind,source="$PWD/docker/collector/config.yaml",target=/etc/otelcol-contrib/config.yaml,readonly --mount type=bind,source="$o",target=/out "$img"`. 3. `for i in $(seq 20); do c=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{"resourceMetrics":[{"scopeMetrics":[{"metrics":[{"name":"m07","gauge":{"dataPoints":[{"asInt":"1","timeUnixNano":"1764612000000000000"}]}}]}]}]}' http://127.0.0.1:14318/v1/metrics); [ "$c" = 200 ] && break; sleep 0.5; done; echo "$c"` (retries up to 20 × 0.5 s while the collector starts). 4. `docker stop bench-m07-collector; docker rm bench-m07-collector`. 5. `jq -r '.resourceMetrics[]?.scopeMetrics[]?.metrics[]?.name' "$o/telemetry.jsonl"`. | Step 3 prints `200`. Step 5 prints `m07` (OTLP metrics reach `telemetry.jsonl`, Amendment Q#25). `docker ps -a --filter name=bench-m07 -q` prints nothing. |
| M08 | 37 | 1. Complete M01. 2. Run `jq -r 'select(.url\|test("/v1/messages")) \| "\(.method) \(.status)"' runs/<suite>/smoke-edit-r1/telemetry/egress.jsonl` | Lists at least one `POST 200` (a model call went through the proxy; M03 alone also passes on Claude CLI side calls). |
