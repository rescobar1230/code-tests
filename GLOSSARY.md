# Agent Test Bench

A template for running coding-agent harnesses against repeatable tasks inside containers, to measure performance and surface harness bugs.

## Language

### Subjects

**Harness**:
The agent program under test (CLI, tool loop, planner, subagent orchestration), at a specific version, paired with a model.
_Avoid_: Agent, bot, tool

### Tests

**Task**:
A self-contained fixture repository plus a prompt plus a Check, measuring what a Harness can accomplish.
_Avoid_: Test, case, challenge, benchmark

**Probe**:
A Task-like fixture targeting one known Harness failure mode; it has no Tier and passes on correct Harness behavior, not on difficulty overcome.
_Avoid_: Edge case, stress test

**Check**:
The deterministic oracle that decides whether a Run passed.
_Avoid_: Grader, verifier, judge

**Reference DAG**:
The Task author's decomposition of a Task into slices with dependencies and per-slice time estimates; the baseline for judging a Harness's Plan and parallelism.
_Avoid_: Golden plan, solution outline

**Oracle**:
A separate, pinned model that plays the user during a Run, answering grill questions and granting Approvals from the Task Brief.
_Avoid_: Simulated user, mock user

**Task Brief**:
The private, complete statement of a Task's intended design, readable only by the Oracle.
_Avoid_: Hidden spec, answer key

**Estimated Time**:
The expected wall time of a Run of a Task: author-guessed until replaced by the median of calibration Runs.
_Avoid_: Duration, ETA

**Adapter**:
The per-Harness bridge that drives a Harness headlessly, relays its questions and Approval requests to the Oracle, and resumes it after a kill.
_Avoid_: Driver, shim, wrapper

**Fault**:
A deliberate, deterministically triggered interruption of a Run: a rate-limit or server error, a dropped connection, or a killed Harness process.
_Avoid_: Chaos, injected error

**Recovery**:
How a Run continues after any interruption, injected or natural: time to resume, work redone, state lost, and final verdict.
_Avoid_: Resilience, retry

**Contamination**:
A Run's access to a known upstream solution for its Task, flagged on the Run.
_Avoid_: Leak, cheating

**Tier**:
The difficulty rank of a Task: Medium, Hard, or Expert.
_Avoid_: Level, difficulty score

**Suite**:
A user-requested batch of Runs selected by Tier, Task, or Probe; Tasks of the Expert Tier are included only when named.
_Avoid_: Sweep, batch, benchmark run

### Execution

**Run**:
One execution of one Task or Probe by one Harness in a fresh container.
_Avoid_: Trial, attempt, episode

**Run Metrics**:
Measurements of a Run derived from its telemetry (wall time, tokens, tool calls, errors, retries), recorded separately from the Check verdict.
_Avoid_: Score, stats
