"""Shared value types for the Agent Test Bench.

Every module imports its cross-module types from here. Unit 01 writes this
file in full; it holds no stubs and is frozen after Unit 01 lands.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


class Verdict(enum.StrEnum):
    """Outcome of a Run's Check."""

    PASS = "pass"  # noqa: S105 (a verdict, not a password)
    FAIL = "fail"


class Flag(enum.StrEnum):
    """Condition recorded on a Run independently of its Verdict."""

    TIMEOUT = "timeout"


class SubjectKind(enum.StrEnum):
    """What a Run executes."""

    PROBE = "probe"


@dataclass(frozen=True, slots=True)
class ProbeSpec:
    """A Probe as loaded from the catalog."""

    id: str
    prompt: str
    cap_seconds: int
    fixture_dir: Path
    check_dir: Path
    check_command: str


@dataclass(frozen=True, slots=True)
class Mount:
    """A host path bind-mounted into the Harness container."""

    source: Path
    target: str
    read_only: bool = True


@dataclass(frozen=True, slots=True)
class HarnessContext:
    """Facts about the sandbox that an Adapter needs to build its invocation."""

    workdir: str
    home: str
    proxy_url: str
    otlp_endpoint: str
    ca_cert_path: str
    no_proxy: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HarnessInvocation:
    """How to start a Harness inside the Harness container.

    ``env`` holds non-secret variables only. ``secret_names`` lists the host
    environment variables passed through by name, never by value.
    """

    argv: tuple[str, ...]
    env: Mapping[str, str]
    secret_names: tuple[str, ...]
    mounts: tuple[Mount, ...]


@dataclass(frozen=True, slots=True)
class HarnessOutcome:
    """What an Adapter reads from a finished Harness process."""

    exit_code: int
    completed: bool
    final_text: str
    error: str | None


class Adapter(Protocol):
    """The only Harness-specific part of the bench."""

    @property
    def name(self) -> str:
        """Return the Harness name recorded on every Run."""
        ...

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return host environment variable names this Adapter needs."""
        ...

    def invocation(self, prompt: str, context: HarnessContext) -> HarnessInvocation:
        """Return how to start the Harness on ``prompt``."""
        ...

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Interpret the Harness process's exit code and captured stdout."""
        ...


@dataclass(frozen=True, slots=True)
class ExecResult:
    """Result of one command run inside a container."""

    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    seconds: float


@dataclass(frozen=True, slots=True)
class RunSpec:
    """One planned Run."""

    suite_id: str
    run_id: str
    probe: ProbeSpec
    run_dir: Path


@dataclass(frozen=True, slots=True)
class Headline:
    """Headline Run Metrics shown in the Suite report."""

    wall_seconds: float
    tokens_total: int
    egress_requests: int


@dataclass(frozen=True, slots=True)
class RunRecord:
    """The durable result of one Run, written as ``run.json``."""

    suite_id: str
    run_id: str
    subject_id: str
    kind: SubjectKind
    harness: str
    verdict: Verdict
    flags: tuple[Flag, ...]
    fault: str | None
    started_at: str
    ended_at: str
    harness_exit_code: int | None
    harness_error: str | None
    check_exit_code: int | None
    headline: Headline


@dataclass(frozen=True, slots=True)
class SuiteResult:
    """Every Run of one Suite, in execution order."""

    suite_id: str
    records: tuple[RunRecord, ...] = field(default_factory=tuple)
