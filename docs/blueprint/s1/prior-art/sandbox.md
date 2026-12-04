# Prior art: sandbox

Glue with no row: `RunPaths.under` (field mapping), `Sandbox.__init__` (binding), `Sandbox.context` (constants into `HarnessContext`).

All GitHub URLs are pinned to the commit the search returned. Snippets below are quoted for reading only; `verbatim` rows may be adapted under the attribution comment from `conventions.md`. Every snippet runs `docker` without the `check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=` set that `conventions.md` requires; Builders add it.

| Function | Source | Author | Licence | Use | Traced against |
|---|---|---|---|---|---|
| `ensure_harness_image` | https://github.com/ApodexAI/FrontierAgent/blob/0991a7a9f8cb39ad43939aa6fa8a039226a04ef1/apodex/docker.py#L149-L182 | ApodexAI | Apache-2.0 | verbatim (`image_exists`, the `docker build -t` argv); `check=True` replaced by a `SandboxError` on non-zero exit | SBX-28, SBX-29 |
| `Sandbox.__enter__` | https://github.com/SREGym/SREGym/blob/41ddeeaca5806912e3a8043b5487104e09b74d4d/sregym/service/docker_egress.py#L193-L256 and #L332-L358 | SREGym | MIT | verbatim (internal network, `network connect bridge` for the proxy, CA polling loop with deadline, `except BaseException: close(); raise`) | SBX-06, SBX-07, SBX-27 |
| `Sandbox.__exit__` | https://github.com/RISE-X-Lab/SPROUT/blob/6b73b753d27d1829630f0f840e11d749f4f49dac/src/sprout/worker/run/reap.py#L296-L315 (list by `--filter label=`), plus https://github.com/zorba-processor/zorba/blob/e2861e09923a7bbb7c7f23ca3833beaf98e08a42/bench/agents/harness.py#L608-L616 (best-effort `rm -f` then `network rm`, return codes ignored) | RISE-X-Lab; zorba-processor | Apache-2.0; Apache-2.0 | pattern-only (SPROUT drives podman with JSON output; zorba removes by name); body written fresh: `docker stop` proxy, `docker stop` collector, then `docker rm -f` every `docker ps -aq --filter label=bench.run=<id>`, `docker network rm` every `docker network ls -q --filter label=bench.run=<id>`, swallowing every failure | SBX-24, SBX-25, SBX-26 |
| `Sandbox.seed_worktree` | Python 3.14 standard library: `shutil.copytree(fixture_dir, worktree, symlinks=True, dirs_exist_ok=True)`; https://docs.python.org/3.14/library/shutil.html#shutil.copytree (`copy_function` default `copy2` preserves mode; `symlinks=True` copies links as links, dangling included; a failed file copy raises `shutil.Error`, an `OSError` subclass, mapped to `SandboxError` `copy <fixture_dir>: <error>`) | Python Software Foundation | PSF-2.0 (stdlib call, nothing copied) | pattern-only | SBX-04, SBX-05, SBX-30 |
| `Sandbox.run_harness` | https://github.com/Ataraxy-Labs/sem/blob/099315b0edbf26d9214cf15f1d2fb88946d8a1d1/witness/sandbox.py#L51-L71 | Ataraxy-Labs | Apache-2.0 | verbatim (`docker run --rm --name <name> --user 1000:1000 -v …` argv; `subprocess.TimeoutExpired` → `docker kill <name>`); adapt: `--user os.getuid():os.getgid()`, `--network bench-<id>`, `-e NAME` for secrets with `env=environ`, `--mount type=bind`, keep partial output from the exception, report 137 | SBX-11..SBX-18 |
| `Sandbox.run_check` | Same row as `run_harness` (the snippet already uses `--network none` and `:ro` mounts) | Ataraxy-Labs | Apache-2.0 | verbatim, as above with `--network none`, `readonly` mounts, `-w /check` | SBX-19..SBX-23 |

## `ensure_harness_image`

```python
def image_exists(image: str = IMAGE) -> bool:
    probe = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True, text=True,
    )
    return probe.returncode == 0
```

```python
    cmd = ["docker", "build", "-t", image, str(root)]
    if quiet:
        cmd.insert(2, "--quiet")
    subprocess.run(cmd, check=True)
```

Adapt: `root` is `assets_dir / "docker" / "harness"`; on non-zero exit raise `SandboxError` holding `build` and the first non-empty stderr line (SBX-29).

## `Sandbox.__enter__`

```python
        try:
            self._prepare_state()
            state_dir = self._tmp_dir
            if state_dir is None:
                raise RuntimeError("Filtered egress state is not initialized")
            self._run_docker_checked(
                ["docker", "network", "create", "--internal", self._network_name],
                "create the filtered egress network",
```

```python
            self._run_docker_checked(
                ["docker", "network", "connect", "bridge", self._proxy_name],
                "connect the egress proxy to the internet",
            )
            self._copy_proxy_certificate()
            ...
        except BaseException:
            self.close()
            raise
```

```python
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            ...
            running = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Running}}", self._proxy_name],
                capture_output=True,
                text=True,
            )
            if running.returncode != 0 or running.stdout.strip() != "true":
                logs = subprocess.run(
                    ["docker", "logs", self._proxy_name],
                    capture_output=True,
                    text=True,
                )
                raise RuntimeError(f"Filtered egress proxy stopped during startup: {logs.stderr or logs.stdout}")
            time.sleep(0.25)
        else:
            raise TimeoutError("Timed out while waiting for the filtered egress proxy certificate")
```

Adapt: no `docker cp`; the CA appears directly in the bind-mounted `ca_dir` as `mitmproxy-ca-cert.pem`, so the loop polls `(ca_dir / "mitmproxy-ca-cert.pem").stat().st_size > 0`, with deadline `CA_WAIT_SECONDS`. Create the proxy with `docker create … --network bench-<id> --network-alias proxy`, then `docker network connect bridge`, then `docker start` (Drafter probe order). Every `docker` call adds `--label bench.run=<id>`. Errors become `SandboxError`, never `RuntimeError`/`TimeoutError`.

## `Sandbox.__exit__`

```python
    def close(self):
        logs = subprocess.run(["docker", "logs", self.proxy],
                              capture_output=True, text=True)
        with open(self.log_path, "a") as f:
            f.write(logs.stdout + logs.stderr)
        subprocess.run(["docker", "rm", "-f", self.proxy],
                       capture_output=True)
        subprocess.run(["docker", "network", "rm", self.net],
                       capture_output=True)
```

```python
        raw = self._podman("network", "ls", "--filter", "label=" + MANAGED_LABEL, "--format", "json")
        ...
        raw = self._podman("ps", "-a", "--filter", "label=" + MANAGED_LABEL, "--format", "json")
```

Approach only (licence allows verbatim, fit does not): stop proxy, stop collector (flushes `telemetry.jsonl`; Drafter probe: 3 of 3 runs flushed both the file_log record and the span after `docker stop`), then remove by label so containers from a half-finished `run_harness` are also caught. `subprocess.TimeoutExpired` and `OSError` are swallowed too ("Never raises").

## `Sandbox.run_harness` / `Sandbox.run_check`

```python
        args = ["docker", "run", "--rm", "--name", name, "--network", "none", "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges", "--pids-limit", "256", "--memory", "2g", "--cpus", "2",
                "--user", "1000:1000", "--tmpfs", "/work:rw,exec,size=1500m,mode=1777", "--tmpfs", "/tmp:rw,exec,size=512m,mode=1777",
                "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "NO_COLOR=1",
                "-v", f"{clone}:/src:ro", "-v", f"{tmp / 'inst'}:/inst:ro", "-v", f"{tmp / 'harness'}:/harness:ro",
                "-v", f"{tmp / 'out'}:/out:rw", "-v", f"{rt}:/opt/witness:ro"]
        ...
        try:
            p = subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT_S)
            rc, so, se = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired as e:
            subprocess.run(["docker", "kill", name], capture_output=True)
            rc, so, se = -9, str(e.stdout or ""), "timeout"
```

Adapt: drop the tmpfs, resource, and capability flags (not in this Slice's contract); `rc` on the cap is `137` and `timed_out=True`; `TimeoutExpired.stdout`/`.stderr` may be `bytes` or `None` even with `text=True`, so decode with `errors="replace"` (SBX-17 expects `stdout == "started\n"`). After the kill, `docker rm -f <name>` before returning (SBX-17 "removed before this returns"). `seconds` from `time.monotonic()`.

## Queries

| Source | Query | Hits |
|---|---|---|
| SOFA | `build docker image only if missing docker image inspect subprocess`, tag `python`, `min_trust_score=60` / `=1` | 0 / 1, unrelated (`3eef4e4f-21c0-4e33-9f71-0f093b233710`, source-built Python, score 15) |
| SOFA | `docker internal network proxy container only egress`, 60 / 1 | 0 / 1, unrelated (`a26e1080-955d-4af2-bd87-db8e4bab21aa`, BACnet in Kubernetes, 15) |
| SOFA | `remove docker containers and networks by label filter cleanup`, 60 / 1 | 0 / 0 |
| SOFA | `docker run subprocess timeout kill container`, 60 / 1 | 0 / 1, unrelated (`a1b44506-6878-40c4-b8d5-175a85349aba`, flock and process groups, 15) |
| SOFA | `copy directory tree preserving symlinks and file modes`, 60 / 1 | 0 / 2, unrelated (`ac03f7cd-…` symlink guard TIL, 55; `02bd2099-…` export folders, 33) |
| SOFA | `docker container read-only bind mount network none`, 60 / 1 | 0 / 0 |
| GitHub code | `"docker", "image", "inspect"` | 10 (FrontierAgent chosen: Apache-2.0, 5457 stars, not a fork) |
| GitHub code | `"docker", "network", "create", "--internal"` | 10 (SREGym chosen: MIT, 436 stars; raptor NOASSERTION and AiSOC AGPL-3.0 rejected) |
| GitHub code | `"--filter", "label=` | 10 (SPROUT, Apache-2.0) |
| GitHub code | `"--network", "none"` | 10 (sem chosen: Apache-2.0, 3474 stars; dangerzone AGPL-3.0, DeLM NOASSERTION rejected) |
| GitHub code | `"docker", "kill" TimeoutExpired` | 0 |
| GitHub code | `copytree symlinks=True copy_function` | 0 (stdlib suffices) |
| Stack Overflow | `docker run subprocess timeout container keeps running` [python], accepted | 0 |
| Stack Overflow | `copy directory preserving symlinks permissions` [python], accepted | 0 |
| Stack Overflow | `check docker image exists subprocess` [python], accepted | 0 |
| Stack Overflow | `remove docker containers by label` [python], accepted | 1, unrelated (69527027) |
