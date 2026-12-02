# Slice plan: Agent Test Bench

Spec: rescobar1230/code-tests#1 (88 active stories, none superseded).

Each Slice is a vertical tracer: after it merges, `bench` runs end to end for its stories.

| Slice | Title | Stories | Modules added or changed | Why here |
|---|---|---|---|---|
| 1 | Walking skeleton: one Probe Run on omp | 1, 4, 15, 25, 36, 37, 42, 62, 66, 70, 71, 72 | Suite CLI, Scheduler (thin), Run executor, Adapter interface + omp Adapter (direct prompt), Egress proxy (logging only), Telemetry collector, Reporter (per-Run rows), Task/Probe loader | Probes need no Oracle or planning phases, so they reach every core module at its thinnest: CLI, container, Harness, proxy, collector, Check, report. |
| 2 | Task Runs through the full workflow with the Oracle | 3, 18, 20, 23, 24, 26, 27, 28, 29, 30, 35, 63 | Oracle service, omp Adapter (question and Approval relay, resume), Run executor (GitHub test-org repo, time cap from Estimated Time), Task loader (Task Brief, Estimated Time) | Builds on the skeleton's Run path; adds the planning workflow that every Medium, Hard, and Expert Run needs. |
| 3 | Run Metrics and plan analysis | 19, 31, 32, 33, 54, 55, 56, 57, 58, 59, 60, 61 | Metrics deriver, Oracle (pinning, token accounting, Task Brief coverage), Task loader (Reference DAG), Reporter (metric columns) | Token and time per phase and actor is the user's first measurement goal; it needs Slice 2's phases and Oracle. |
| 4 | Suite selection, repeats, and concurrency | 2, 5, 6, 7, 8, 10, 11, 12, 13, 14, 16, 17 | Suite CLI (flags), Scheduler (expansion, repeats, slots, Expert isolation, Probe pool, ordering), Run executor (resource limits, shared worktree) | Turns single Runs into real Suites; ordering needs Slice 2's Estimated Time. |
| 5 | Egress control, Contamination, and secrets | 21, 22, 38, 39, 40, 43, 44, 45 | Egress proxy (denylist, open web, research capture), Secret scanner, Run executor (test-org token scope, cleanup), Metrics deriver (research behaviour) | Must precede the adapted Tasks in Slice 6 so their denylists are enforced from their first Run. |
| 6 | Task catalog | 41, 83, 84, 85, 86, 87 | Task catalog (15 Tasks: fixtures, prompts, Task Briefs, Checks, reference solutions, Reference DAGs), `bench validate-task` | After this Slice the user can run Medium and Hard Suites and measure tokens, the stated first priority. |
| 7 | Interruptions and Recovery | 34, 46, 47, 48, 49, 50, 51, 52, 53 | Egress proxy (Fault injection, `infra` tagging), Scheduler (Fault assignment), Run executor (kill and resume), Metrics deriver (Recovery), Reporter (clean versus interrupted), Oracle relay (unrouted questions) | Needs Slice 4's repeats to assign Faults and Slice 2's resume; deferred until the clean baseline exists. |
| 8 | Probe catalog | 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 88 | Probe catalog (10 Probes with fixtures, behavioural Checks, reference outcomes), `bench validate-task` for Probes | Probe Runs already work from Slice 1; the full catalog follows the Task work the user prioritised. |
| 9 | Aggregate reporting and calibration | 9, 64, 65, 67, 68, 69 | Reporter (aggregates, "single sample", token cap suggestion, `infra` separation), Calibration | Aggregates need repeats (Slice 4), metrics (Slice 3), and `infra` tags (Slice 7). |
