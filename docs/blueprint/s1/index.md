# Blueprint s1: Walking skeleton: one Probe Run on omp

- **Spec:** rescobar1230/code-tests#1
- **Slice plan:** `docs/blueprint/slice-plan.md`, issue #2
- **Blueprint issue:** #3
- **Mode:** Greenfield. No Reference source.
- **SOFA:** in use (read-only, pattern-only). The project is not commercial.
- **Profile:** `python-cli` (`/home/rigo/.omp/agent/blueprint-defaults.md`).

## Stories in this Slice

1, 4, 15, 25, 36, 37, 42, 62, 66, 70, 71, 72.

## Sheets

- `index.md` (this file)
- `structure.md`: file tree and owners
- `materials.md`: versions, commands, credentials manifest, fixtures manifest
- `conventions.md`: rules a reviewer checks against
- `sequence.md`: Units, blocking edges, concurrency, seam contract
- `interfaces/`: public stubs, one tree mirroring `src/`
- `tests/<seam>.md`: test tables per seam; `tests/acceptance.md`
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
