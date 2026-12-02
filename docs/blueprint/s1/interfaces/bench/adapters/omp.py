"""The omp Adapter: headless ``omp -p --mode json`` over the Claude Code subscription."""

from __future__ import annotations

from pathlib import Path

from bench.model import HarnessContext, HarnessInvocation, HarnessOutcome

OAUTH_SECRET = "CLAUDE_CODE_OAUTH_TOKEN"  # noqa: S105 (a variable name, not a value)
OMP_FLAGS = (
    "-p",
    "--mode",
    "json",
    "--no-session",
    "--no-title",
    "--approval-mode",
    "yolo",
    "--no-lsp",
)


class OmpAdapter:
    """Drive omp headlessly inside the Harness container."""

    def __init__(self, host_home: Path, assets_dir: Path) -> None:
        """Locate host assets relative to ``host_home`` and the repository ``assets_dir``.

        Binaries: ``<host_home>/.omp/bin/omp`` and ``<host_home>/.local/bin/claude``
        (symlinks resolved). Extension: ``<host_home>/.omp/agent/extensions/claude-code``.
        Config: ``<assets_dir>/docker/harness/omp-config.yml``.
        """
        raise NotImplementedError

    @property
    def name(self) -> str:
        """Return ``"omp"``."""
        raise NotImplementedError

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return ``(OAUTH_SECRET,)``."""
        raise NotImplementedError

    def invocation(self, prompt: str, context: HarnessContext) -> HarnessInvocation:
        """Build ``omp <OMP_FLAGS> <prompt>`` with proxy, CA, and OTEL environment.

        Raises ``AdapterError`` naming the first host asset that does not exist.
        """
        raise NotImplementedError

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Interpret omp's JSON-mode stdout via its last ``agent_end`` event."""
        raise NotImplementedError
