# Test table: sandbox (`SBX-*`)

Seam: `bench.sandbox` (`interfaces/bench/sandbox.py`). Stories 15, 37, 42, 62. Tests live in `tests/test_sandbox.py`.

## Shared setup

- `ROOT` is `bench.config.repo_root()`; it holds Unit 05's `docker/proxy/addon.py` and `docker/collector/config.yaml` and Unit 04's `docker/harness/Dockerfile` (full text below).
- `EDIT_OK` is `tests/fixtures/catalog/probes/edit-ok/`. Read off the fixture with `cat`: `fixture/README.md` is `edit-ok fixture\n`; `check/check.sh` prints nothing and exits 0 iff `/work/answer.txt` is exactly `edit-ok prompt\n`, prints `answer.txt missing` and exits 1 when the file is absent, prints `answer.txt mismatch` and exits 1 otherwise.
- `EDIT_OK_SPEC` is `ProbeSpec(id="edit-ok", prompt="edit-ok prompt", cap_seconds=600, fixture_dir=EDIT_OK / "fixture", check_dir=EDIT_OK / "check", check_command="bash check.sh")` built directly, so the sandbox rows do not depend on the catalog Unit.
- `SUITE` is `"20261204T014208Z"`, the shape of `scheduler.new_suite_id`; `{SUITE}` inside a literal stands for that value. `sbx(id)` means `Sandbox(SUITE, id, RunPaths.under(tmp_path / id), ROOT)`. Docker rows use the `harness_image` fixture.
- `inv(script)` means `HarnessInvocation(argv=("bash", "-c", script), env={}, secret_names=(), mounts=())`. `ENV` means `dict(os.environ)` (the `docker` child process needs `PATH`).
- `ps(id)` means the stdout of `docker ps -a --filter label=bench.run={SUITE}/<id> --format '{{.Names}}'`; `nets(id)` means the stdout of `docker network ls --filter label=bench.run={SUITE}/<id> --format '{{.Name}}'`. Empty means the empty string after `strip()`.
- Network facts were confirmed by the Drafter with throwaway containers on Docker 29.10 using the pinned images: a curl to `http://1.1.1.1/` from an `--internal` network exits 7 with `Failed to connect`; a curl to `https://example.com` exits 6 with `Could not resolve host`; through the proxy with the mitmproxy CA it returns `200`; a `GET` through the proxy to `http://collector:4318/v1/traces` returns `405`; with `--network none` a curl via `-x http://proxy:8080` exits 5 with `Could not resolve proxy: proxy`; writing to a `readonly` bind mount fails with `Read-only file system`; a `--mount type=bind` whose source is missing fails with `bind source path does not exist`.

## Rows

| Id | Function | Input (literal) | Expected (literal) | Source | Marks |
|---|---|---|---|---|---|
| SBX-01 | `RunPaths.under` | `RunPaths.under(Path("/r"))` | `RunPaths(run_dir=Path("/r"), worktree=Path("/r/worktree"), home=Path("/r/home"), ca_dir=Path("/r/ca"), telemetry_dir=Path("/r/telemetry"), telemetry_file=Path("/r/telemetry/telemetry.jsonl"), egress_file=Path("/r/telemetry/egress.jsonl"))` | `under` docstring (subdirectories, `telemetry_file`, `egress_file`) | |
| SBX-02 | `RunPaths.under` | `RunPaths.under(tmp_path / "run")` | `(tmp_path / "run").exists()` is `False` | `under` docstring "Pure: creates nothing on disk" | |
| SBX-03 | `Sandbox.context` | `sbx("sbx-03").context()`, never entered | `HarnessContext(workdir="/work", home="/home/bench", proxy_url="http://proxy:8080", otlp_endpoint="http://collector:4318", ca_cert_path="/etc/bench/ca.pem", no_proxy=("127.0.0.1", "localhost", "collector"))`; `ps("sbx-03")` empty | `context` docstring; module constants `WORKDIR`, `HOME`, `PROXY_URL`, `OTLP_ENDPOINT`, `CA_CERT_PATH`, `NO_PROXY` | docker |
| SBX-04 | `Sandbox.seed_worktree` | Fixture dir `src` in `tmp_path` holding `a.txt` = `alpha\n` (mode `0o644`), `bin/run.sh` = `#!/bin/sh\n` (mode `0o755`), symlink `link` → `a.txt`, symlink `dangling` → `missing.txt`. `paths.worktree.mkdir(parents=True)`, then `sbx("sbx-04").seed_worktree(src)` without entering | `(wt / "a.txt").read_text() == "alpha\n"`; `stat.S_IMODE((wt / "a.txt").stat().st_mode) == 0o644`; `stat.S_IMODE((wt / "bin/run.sh").stat().st_mode) == 0o755`; `(wt / "link").is_symlink()` and `os.readlink(wt / "link") == "a.txt"`; `(wt / "dangling").is_symlink()` and `os.readlink(wt / "dangling") == "missing.txt"`; `src` listing and bytes unchanged | Story 15; `seed_worktree` docstring "preserving modes and symlinks", "dangling ones too", "uses no Docker" | |
| SBX-05 | `Sandbox.seed_worktree` | `paths.worktree.mkdir(parents=True)`, then `seed_worktree(EDIT_OK / "fixture")` | `sorted(p.name for p in wt.iterdir()) == ["README.md"]`; `(wt / "README.md").read_text() == "edit-ok fixture\n"`; `EDIT_OK / "fixture"` still lists only `README.md` with the same bytes | Story 15; fixture `edit-ok/fixture/README.md` (`cat`); docstring "Never modifies `fixture_dir`" | |
| SBX-06 | `Sandbox.__enter__` | `with sbx("sbx-06") as sb:` then inspect inside the block | `paths.worktree`, `paths.home`, `paths.ca_dir`, `paths.telemetry_dir` are directories; `paths.egress_file` exists; `paths.ca_dir / "mitmproxy-ca-cert.pem"` exists, its first line is `-----BEGIN CERTIFICATE-----`, its `st_uid == os.getuid()`; `sorted(ps("sbx-06").split()) == ["bench-{SUITE}-sbx-06-collector", "bench-{SUITE}-sbx-06-proxy"]`; `nets("sbx-06").strip() == "bench-{SUITE}-sbx-06"`; `__enter__` returned `sb` itself | Module docstring (network, collector, proxy, CA in `<run_dir>/ca`); `__enter__` docstring (directories, empty `egress_file`, container names, CA file name); conventions "Every resource a Run creates carries the label"; Drafter probe (CA file owner = host uid) | docker |
| SBX-07 | `Sandbox.__enter__` | Inside `with sbx("sbx-07"):` run `docker network inspect bench-{SUITE}-sbx-07 --format '{{.Internal}}'`, `docker inspect bench-{SUITE}-sbx-07-proxy --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}'`, same for `bench-{SUITE}-sbx-07-collector` | Network inspect prints `true`; proxy networks, split and sorted, `["bench-{SUITE}-sbx-07", "bridge"]`; collector networks `["bench-{SUITE}-sbx-07"]` | Story 37; module docstring "internal network … (no route to the internet)", proxy "also attached to the default `bridge` network so it alone can reach the internet" | docker |
| SBX-08 | `Sandbox.run_harness` | Inside `with sbx("sbx-08") as sb:` `sb.run_harness(inv("curl -sS -m 5 -o /dev/null http://1.1.1.1/"), 30, ENV)` and `sb.run_harness(inv("curl -sS -m 5 -o /dev/null https://example.com/"), 30, ENV)` | First: `exit_code == 7`, `"Failed to connect" in stderr`, `timed_out is False`. Second: `exit_code == 6`, `"Could not resolve host" in stderr` | Story 37; module docstring "Harness container … on the internal network only"; Drafter probe (curl exit codes on an internal network) | docker |
| SBX-09 | `Sandbox.run_harness` | Host with internet. Inside `with sbx("sbx-09") as sb:` `sb.run_harness(inv("curl -sS -m 20 --cacert /etc/bench/ca.pem -x http://proxy:8080 -o /dev/null -w '%{http_code}' https://example.com/"), 60, ENV)`; after the block read `paths.egress_file` | `exit_code == 0`, `stdout == "200"`; `egress.jsonl` holds one line whose JSON object has exactly the keys `ts`, `method`, `url`, `status` with `method == "GET"`, `url == "https://example.com/"`, `status == 200` | Story 37; module docstring (proxy reaches the internet, CA); Unit 05 `addon.py` below; Drafter probe (200 through proxy, same line shape) | docker, internet |
| SBX-10 | `Sandbox.run_harness` | Inside `with sbx("sbx-10") as sb:` `sb.run_harness(inv("curl -sS -m 10 -x http://proxy:8080 -o /dev/null -w '%{http_code}' http://collector:4318/v1/traces"), 30, ENV)`; after the block read `paths.egress_file` | `exit_code == 0`, `stdout == "405"`; one egress line with `method == "GET"`, `url == "http://collector:4318/v1/traces"`, `status == 405` | Story 37; module docstring (proxy alias `proxy` port 8080, collector alias `collector` port 4318); Drafter probe (405); needs no internet | docker |
| SBX-11 | `Sandbox.run_harness` | Inside `with sbx("sbx-11") as sb:` `sb.run_harness(inv("id -u; id -g; pwd; echo \"$HOME\"; head -1 /etc/bench/ca.pem; echo x >> /etc/bench/ca.pem"), 30, ENV)` | `stdout == f"{os.getuid()}\n{os.getgid()}\n/work\n/home/bench\n-----BEGIN CERTIFICATE-----\n"`; `exit_code == 1`; `"Read-only file system" in stderr` | `run_harness` docstring (host uid and gid, `HOME` set to `HOME`, worktree is the working directory, CA at `CA_CERT_PATH` read-only); conventions "Harness, Check, and collector containers run as the host uid and gid" | docker |
| SBX-12 | `Sandbox.run_harness` | Inside `with sbx("sbx-12") as sb:` `sb.run_harness(inv("echo w > /work/new.txt && echo h > /home/bench/h.txt"), 30, ENV)` | `exit_code == 0`; `(paths.worktree / "new.txt").read_text() == "w\n"` with `st_uid == os.getuid()`; `(paths.home / "h.txt").read_text() == "h\n"` | `run_harness` docstring "worktree at `WORKDIR` (read-write …), the Run's `home` at `HOME`" | docker |
| SBX-13 | `Sandbox.run_harness` | Inside `with sbx("sbx-13") as sb:` `sb.run_harness(HarnessInvocation(argv=("bash", "-c", "printf '%s|%s' \"$PLAIN\" \"$BENCH_SBX_SECRET\""), env={"PLAIN": "v1"}, secret_names=("BENCH_SBX_SECRET",), mounts=()), 30, {**ENV, "BENCH_SBX_SECRET": "s3cr3t-witness"})` | `exit_code == 0`; `stdout == "v1\|s3cr3t-witness"` | Story 42; `run_harness` docstring "`invocation.env` passes by value; `invocation.secret_names` pass by name from `environ`" | docker |
| SBX-14 | `Sandbox.run_harness` | As SBX-13 but the script is `sleep 5`; while `run_harness` runs in a thread, poll `ps -eo args` on the host every 0.2 s until the container `bench-{SUITE}-sbx-14-harness` appears in `docker ps` | No line of any `ps -eo args` output contains `s3cr3t-witness`; `run_harness` returns `exit_code == 0` | Story 42; module docstring "No secret value ever appears in a `docker` argument list"; conventions "value only in the child process environment (`env=`), never in `argv`" | docker |
| SBX-15 | `Sandbox.run_harness` | Inside `with sbx("sbx-15") as sb:` `sb.run_harness(HarnessInvocation(argv=("bash", "-c", "echo \"${BENCH_SBX_ABSENT-unset}\""), env={}, secret_names=("BENCH_SBX_ABSENT",), mounts=()), 30, {k: v for k, v in ENV.items() if k != "BENCH_SBX_ABSENT"})` | `exit_code == 0`; `stdout == "unset\n"` | `run_harness` docstring "a name absent from `environ` is unset in the container" | docker |
| SBX-16 | `Sandbox.run_harness` | `cfg = tmp_path / "cfg.yml"` holding `cfg: 1\n`. Inside `with sbx("sbx-16") as sb:` `sb.run_harness(HarnessInvocation(argv=("bash", "-c", "cat /home/bench/.omp/agent/config.yml; echo y >> /home/bench/.omp/agent/config.yml"), env={}, secret_names=(), mounts=(Mount(source=cfg, target="/home/bench/.omp/agent/config.yml"),)), 30, ENV)` | `stdout == "cfg: 1\n"`; `exit_code == 1`; `"Read-only file system" in stderr`; `(paths.home / ".omp" / "agent").is_dir()`; `cfg.read_text() == "cfg: 1\n"` | `run_harness` docstring "every `invocation.mounts` entry", "creates, under `home`, every parent directory of a mount target that lies inside `HOME`"; `Mount.read_only` default `True` (`model.py`) | docker |
| SBX-17 | `Sandbox.run_harness` | Inside `with sbx("sbx-17") as sb:` `t0 = time.monotonic(); r = sb.run_harness(inv("echo started; sleep 3600"), 2, ENV)` | `r.timed_out is True`; `r.exit_code == 137`; `r.stdout == "started\n"`; `2 <= r.seconds < 30`; `time.monotonic() - t0 < 30`; then `docker ps -a --filter name=bench-{SUITE}-sbx-17-harness -q` is empty | `run_harness` docstring "On the cap the container is killed and `timed_out` is true; `exit_code` is then 137 and `stdout`/`stderr` hold what the container wrote before the kill", "removed before this returns" | docker |
| SBX-18 | `Sandbox.run_harness` | Inside `with sbx("sbx-18") as sb:` `sb.run_harness(inv("echo out; echo err >&2; exit 3"), 30, ENV)` | `ExecResult` with `exit_code == 3`, `stdout == "out\n"`, `stderr == "err\n"`, `timed_out is False`, `seconds >= 0` | `ExecResult` (`model.py`); `run_harness` docstring "to completion" | docker |
| SBX-19 | `Sandbox.run_check` | Inside `with sbx("sbx-19") as sb:` `sb.seed_worktree(EDIT_OK / "fixture")`, write `paths.worktree / "answer.txt"` = `edit-ok prompt\n`, then `sb.run_check(EDIT_OK_SPEC)` | `exit_code == 0`; `stdout == ""`; `timed_out is False`; then `docker ps -a --filter name=bench-{SUITE}-sbx-19-check -q` is empty | Story 25; fixture `edit-ok/check/check.sh` (`cat`: silent pass); `run_check` docstring | docker |
| SBX-20 | `Sandbox.run_check` | As SBX-19 without writing `answer.txt` | `exit_code == 1`; `stdout == "answer.txt missing\n"` | fixture `edit-ok/check/check.sh` (`cat`: first branch) | docker |
| SBX-21 | `Sandbox.run_check` | `chk = tmp_path / "chk"` holding `check.sh` = `echo x > /work/probe.txt\n`. Inside `with sbx("sbx-21") as sb:` `sb.run_check(ProbeSpec(id="ro", prompt="p", cap_seconds=600, fixture_dir=EDIT_OK / "fixture", check_dir=chk, check_command="bash check.sh"))` | `exit_code == 1`; `"Read-only file system" in stderr`; `(paths.worktree / "probe.txt").exists()` is `False` | `run_check` docstring "The worktree is mounted read-only at `WORKDIR`"; Drafter probe (error text) | docker |
| SBX-22 | `Sandbox.run_check` | `check.sh` = `pwd; echo "$HOME"; id -u; curl -sS -m 5 -x http://proxy:8080 http://collector:4318/\n`, otherwise as SBX-21 | `stdout == f"/check\n/home/bench\n{os.getuid()}\n"`; `exit_code == 5`; `"Could not resolve proxy" in stderr` | conventions "The Check container runs with `--network none`"; `run_check` docstring "fresh container with no network", "`/check` (the working directory)", "host uid and gid, with `HOME` set to `HOME`"; Drafter probe (curl exit 5 with `--network none`) | docker |
| SBX-23 | `Sandbox.run_check` | `monkeypatch.setattr(bench.sandbox, "CHECK_CAP_SECONDS", 2)`; `check.sh` = `sleep 60\n`, otherwise as SBX-21 | `timed_out is True`; `exit_code == 137`; `seconds < 30` | `run_check` docstring "cap `CHECK_CAP_SECONDS`, read at call time. On the cap the result is as for `run_harness`" | docker |
| SBX-24 | `Sandbox.__exit__` | `with sbx("sbx-24") as sb: sb.run_harness(inv("true"), 30, ENV)`; after the block | `ps("sbx-24")` empty; `nets("sbx-24")` empty; `docker network ls --filter name=bench-{SUITE}-sbx-24 -q` empty; `paths.run_dir`, `paths.worktree`, `paths.telemetry_file`, `paths.ca_dir / "mitmproxy-ca-cert.pem"` still exist | Story 15; `__exit__` docstring "Removes every container and network labelled `bench.run=<suite_id>/<run_id>`", "never removes `run_dir`" | docker |
| SBX-25 | `Sandbox.__exit__` | `with pytest.raises(RuntimeError, match="boom"): with sbx("sbx-25"): raise RuntimeError("boom")` | The `RuntimeError("boom")` propagates unchanged; afterwards `ps("sbx-25")` and `nets("sbx-25")` empty; `paths.run_dir` exists | `__exit__` docstring "Returns `None`, so an exception raised inside the `with` block propagates", "Never raises" | docker |
| SBX-26 | `Sandbox.__exit__` | `with sbx("sbx-26") as sb: sb.run_harness(FakeAdapter("edit").invocation("sbx prompt", sb.context()), 60, ENV)`; after the block | `(paths.worktree / "answer.txt").read_text() == "sbx prompt\n"`; `paths.egress_file` has one line with `method == "POST"`, `url == "http://collector:4318/v1/traces"`, `status == 200`; `bench.telemetry.headline(paths.telemetry_file, 0.0) == Headline(wall_seconds=0.0, tokens_total=1234, egress_requests=1)` | Story 62; `__exit__` docstring "The collector stops last so the telemetry file is flushed"; `FakeAdapter` docstring (one proxied OTLP request, `FAKE_INPUT_TOKENS + FAKE_OUTPUT_TOKENS` = 1200 + 34); `telemetry.headline` docstring; Drafter probe (record and span flushed after `docker stop`, 3 of 3 runs) | docker |
| SBX-27 | `Sandbox.__enter__` | `Sandbox(SUITE, "sbx-27", RunPaths.under(tmp_path / "sbx-27"), tmp_path / "no-assets")` where `no-assets` is an empty directory; `with` it | Raises `SandboxError`; `str(err)` contains `run` and `bind source path does not exist`, and does not contain `docker run --help`; afterwards `ps("sbx-27")` and `nets("sbx-27")` empty | `__enter__` docstring "`--mount type=bind`, so a missing host path fails the step", "whatever containers and networks were created are removed first"; conventions "`SandboxError` whose message holds the docker verb and the first non-empty stderr line"; Drafter probe (first stderr line of the failed `docker run` is `docker: Error response from daemon: invalid mount config for type "bind": bind source path does not exist: <path>`; the last is `Run 'docker run --help' for more information`) | docker |
| SBX-28 | `ensure_harness_image` | `monkeypatch.setattr(bench.sandbox, "HARNESS_IMAGE", "bench-harness:sbx-28")`; `docker rmi -f bench-harness:sbx-28`; `ensure_harness_image(ROOT)`; then `ensure_harness_image(tmp_path / "empty")` (no `docker/harness` there); finally `docker rmi -f bench-harness:sbx-28` | First call returns `None` and `docker image inspect bench-harness:sbx-28` exits 0; `docker run --rm bench-harness:sbx-28 bash -c 'id; echo "$HOME"; command -v git curl jq python3 bash'` prints `uid=1000(bench) gid=1000(bench) groups=1000(bench)\n/home/bench\n/usr/bin/git\n/usr/bin/curl\n/usr/bin/jq\n/usr/bin/python3\n/usr/bin/bash\n`; second call returns `None` without raising | `ensure_harness_image` docstring "when it is absent", "`assets_dir` is not read, so a second call is a no-op", "read at call time"; `materials.md` (tools, user `bench` uid and gid 1000); Dockerfile below; Drafter probe (output) | docker |
| SBX-29 | `ensure_harness_image` | `HARNESS_IMAGE` patched to `bench-harness:sbx-29` (absent). (a) `ensure_harness_image(tmp_path / "empty")`. (b) `tmp_path / "bad/docker/harness/Dockerfile"` = `FROM debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0\nRUN exit 7\n`; `ensure_harness_image(tmp_path / "bad")` | (a) raises `SandboxError` whose message contains `build` and `not found`. (b) raises `SandboxError` whose message contains `build`. Neither leaves an image: `docker image inspect bench-harness:sbx-29` exits 1 | `ensure_harness_image` docstring "Raises `SandboxError` with Docker's stderr when the build fails"; conventions (verb plus first non-empty stderr line); Drafter probe: for (a) the first stderr line is `ERROR: failed to build: unable to prepare context: path "<dir>/docker/harness" not found`; for (b) the first stderr line is BuildKit progress (`#0 building with "default" instance using docker driver`), so (b) pins only the verb | docker |
| SBX-30 | `Sandbox.seed_worktree` | skip when `os.geteuid() == 0`. Fixture dir `src` in `tmp_path` holding `a.txt` = `alpha\n` and `locked.txt` = `x\n` with mode `0o000`. `paths.worktree.mkdir(parents=True)`, then `sbx("sbx-30").seed_worktree(src)` without entering; restore `locked.txt` mode `0o644` in teardown | raises `SandboxError` (not `shutil.Error`) whose `str()` starts with `f"copy {src}: "` and contains `Permission denied` | `seed_worktree` docstring (`copy <fixture_dir>: <error>`); `conventions.md` Errors | |
| SBX-31 | `Sandbox.__enter__` | `(tmp_path / "file").write_text("x\n")`; `paths = RunPaths.under(tmp_path / "file" / "sbx-31")`; enter `Sandbox(SUITE, "sbx-31", paths, ROOT)` | raises `SandboxError` with `str(err) == f"create {paths.run_dir}: [Errno 20] Not a directory: '{paths.run_dir}'"` (the Run directory is created first, before any Docker call, so the row needs no Docker) | `__enter__` docstring (`run_dir` first; `create <path>: <error>`); Deviation 9 on #15; answer to #33 (offline) | |
| SBX-32 | `Sandbox.__enter__` | `paths = RunPaths.under(tmp_path / "sbx-32")`; `paths.run_dir.mkdir()`; enter `Sandbox(SUITE, "sbx-32", paths, ROOT)` | raises `SandboxError` with `str(err) == f"create {paths.run_dir}: [Errno 17] File exists: '{paths.run_dir}'"`; `os.listdir(paths.run_dir) == []` (nothing created inside it); `ps("sbx-32")` and `nets("sbx-32")` are empty | `__enter__` docstring ("must not exist yet"); answer to #30 | docker |
| SBX-33 | `Sandbox.__enter__` | `paths = RunPaths.under(tmp_path / "sbx-33")`; `with Sandbox(SUITE, "sbx-33", paths, ROOT):` enter a second `Sandbox(SUITE, "sbx-33", paths, ROOT)` | the second raises `SandboxError` with `str(err) == f"create {paths.run_dir}: [Errno 17] File exists: '{paths.run_dir}'"`; still inside the first `with`: `sorted(ps("sbx-33").split()) == ["bench-{SUITE}-sbx-33-collector", "bench-{SUITE}-sbx-33-proxy"]` and `nets("sbx-33") == "bench-{SUITE}-sbx-33"` (the refused Sandbox removed nothing of the first) | `__enter__` docstring ("touches no container or network"); story 15 ("Runs never influence each other"); answer to #30; Amendment code review c2 | docker |
| SBX-34 | `Sandbox.__enter__`, `run_harness`, `run_check`, `__exit__` | `bench.sandbox._docker` patched with a fake that records each argument list and returns exit 0 (it writes `ca/mitmproxy-ca-cert.pem` on `start` of the proxy, answers `logs` of the collector with stderr holding `Everything is ready`, `wait` with `0`, `ps -aq` with `c1\nc2\n`, `network ls -q` with `n1\n`). `with Sandbox(SUITE, "sbx-34", paths, ROOT) as sb: sb.run_harness(inv("true"), 30, ENV); sb.run_check(EDIT_OK_SPEC)` | The 7 recorded argument lists that contain `--label`, `--name`, or `--filter` (network create, collector run, proxy create, Harness create, Check create, `ps` and `network ls` cleanup filters) each contain an argument holding `SUITE` | Issue #34 ("every `docker` argv the sandbox emits that carries `--label`/`--name`/`--filter` contains the Suite id"); module docstring (label `bench.run=<suite_id>/<run_id>`) | |
| SBX-35 | `Sandbox.__enter__` | Fake `_docker` as SBX-34. `with Sandbox(SUITE, "sbx-35", paths, ROOT) as sb: sb.run_harness(inv("true"), 30, ENV)` | In the recorded order: the collector's `run` < `["logs", "bench-{SUITE}-sbx-35-collector"]` < the `create` holding `bench-{SUITE}-sbx-35-harness` | Issue #41; `__enter__` docstring ("`docker logs` on the collector is polled until its output holds `Everything is ready`") | |
| SBX-36 | `Sandbox.__enter__` | `monkeypatch.setattr(bench.sandbox, "COLLECTOR_WAIT_SECONDS", 0.5)`; fake `_docker` as SBX-34 but collector `logs` output never holds the line; enter `Sandbox(SUITE, "sbx-36", paths, ROOT)` | Raises `SandboxError` within 10 s whose `str()` contains `bench-{SUITE}-sbx-36-collector`; no `create` was recorded; `["network", "rm", "n1"]` was recorded (cleanup ran) | Issue #41; `__enter__` docstring ("not ready within `COLLECTOR_WAIT_SECONDS` (the message names the collector container)", "removed first") | |
| SBX-37 | `Sandbox.__enter__` | `with sbx("sbx-37"):` run `docker logs bench-{SUITE}-sbx-37-collector` | Its stdout plus stderr contains `Everything is ready` | Issue #41; Drafter probe on the pinned collector image (the line is on stderr, about 1 s after start) | docker |

## Unit 05 files

Unit 05 writes these two files verbatim. The Lead spike-proved both with mitmproxy 12.3.1 and otelcol-contrib 0.166.0; the Drafter re-ran them in a throwaway sandbox matching `__enter__` (records and spans both reach `telemetry.jsonl`). `file_log` is the receiver's current name; the `filelog` alias is deprecated. The `metrics` pipeline was added by Amendment Q#25 (see `index.md`) so omp's OTLP metrics also reach `telemetry.jsonl`; the amended config passes `otelcol-contrib validate` on the pinned image.

### `docker/proxy/addon.py`

```python
"""mitmproxy addon: append one JSON line per response to ``/out/egress.jsonl``."""

import json
import time

from mitmproxy import http

EGRESS_LOG = "/out/egress.jsonl"


def response(flow: http.HTTPFlow) -> None:
    """Record the request's method and URL and the response status."""
    if flow.response is None:
        return
    line = json.dumps(
        {
            "ts": time.time(),
            "method": flow.request.method,
            "url": flow.request.pretty_url,
            "status": flow.response.status_code,
        }
    )
    with open(EGRESS_LOG, "a", encoding="utf-8") as out:
        out.write(line + "\n")
```

### `docker/collector/config.yaml`

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
  file_log:
    include: [/out/egress.jsonl]
    start_at: beginning
    operators:
      - type: json_parser
exporters:
  file:
    path: /out/telemetry.jsonl
service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [file]
    metrics:
      receivers: [otlp]
      exporters: [file]
    logs:
      receivers: [otlp, file_log]
      exporters: [file]
```

## Unit 04 files

Unit 04 writes this file verbatim. Built by the Drafter from the pinned base (`docker build` succeeded; SBX-28's output was read off the built image).

### `docker/harness/Dockerfile`

```dockerfile
FROM debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git curl jq python3 bash \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 1000 bench \
    && useradd --uid 1000 --gid 1000 --home-dir /home/bench --create-home --shell /bin/bash bench

USER bench
WORKDIR /home/bench
```
