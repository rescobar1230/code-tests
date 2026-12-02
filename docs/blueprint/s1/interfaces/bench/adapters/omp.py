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
OMP_TARGET = "/usr/local/bin/omp"
CLAUDE_TARGET = "/usr/local/bin/claude"
CONFIG_ASSET = "docker/harness/omp-config.yml"
OTEL_SERVICE_NAME = "omp"
OTEL_PROTOCOL = "http/protobuf"
NO_AGENT_END = "no agent_end event"


class OmpAdapter:
    """Drive omp headlessly inside the Harness container."""

    def __init__(self, host_home: Path, assets_dir: Path) -> None:
        """Locate host assets relative to ``host_home`` and the repository ``assets_dir``.

        Binaries: ``<host_home>/.omp/bin/omp`` and ``<host_home>/.local/bin/claude``
        (symlinks resolved). Extension: ``<host_home>/.omp/agent/extensions/claude-code``.
        Config: ``<assets_dir>/CONFIG_ASSET``. Touches no filesystem: existence
        is checked, and symlinks resolved, by ``invocation``.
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

        ``argv`` is ``("omp", *OMP_FLAGS, prompt)``; the prompt is one element,
        never split or quoted.

        ``env`` is exactly these nine entries, no more:

        - ``HTTPS_PROXY`` and ``HTTP_PROXY``: ``context.proxy_url``;
        - ``NO_PROXY``: ``",".join(context.no_proxy)`` (omp's claude-code
          extension relays model calls through a local server on 127.0.0.1;
          without ``127.0.0.1`` and ``localhost`` here the relay gets 502);
        - ``SSL_CERT_FILE`` and ``NODE_EXTRA_CA_CERTS``: ``context.ca_cert_path``;
        - ``HOME``: ``context.home`` (omp writes under ``$HOME/.omp``);
        - ``OTEL_EXPORTER_OTLP_ENDPOINT``: ``context.otlp_endpoint``;
        - ``OTEL_EXPORTER_OTLP_PROTOCOL``: ``OTEL_PROTOCOL``;
        - ``OTEL_SERVICE_NAME``: ``OTEL_SERVICE_NAME``.

        ``PI_CLAUDE_CODE_COMMAND`` is not set: ``claude`` is found on ``PATH``
        at ``CLAUDE_TARGET``.

        ``secret_names`` is ``(OAUTH_SECRET,)``; the Claude Code CLI reads it
        from its environment.

        ``mounts`` is exactly these four, in this order, all read-only:

        1. ``<host_home>/.omp/bin/omp`` with symlinks resolved, at ``OMP_TARGET``;
        2. ``<host_home>/.local/bin/claude`` with symlinks resolved, at
           ``CLAUDE_TARGET``;
        3. ``<host_home>/.omp/agent/extensions/claude-code`` at
           ``f"{context.home}/.omp/agent/extensions/claude-code"``;
        4. ``<assets_dir>/CONFIG_ASSET`` at ``f"{context.home}/.omp/agent/config.yml"``.

        Raises ``AdapterError`` naming the first host asset, in mount order,
        that does not exist (a dangling symlink counts as missing). Its message
        is ``f"omp: missing host asset {path}"`` where ``path`` is the located
        path before symlink resolution.
        """
        raise NotImplementedError

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Interpret omp's JSON-mode stdout via its last ``agent_end`` event.

        ``stdout`` holds one JSON event per line. Lines that are blank, not
        valid JSON, or not a JSON object are skipped. Only the last event whose
        ``type`` is ``"agent_end"`` is read; "last assistant message" below is
        the last element of its ``messages`` list whose ``role`` is
        ``"assistant"``.

        - ``exit_code``: the argument, unchanged.
        - ``completed``: true only when ``exit_code`` is 0, that event's
          ``isTerminal`` is ``true``, and the last assistant message's
          ``stopReason`` is not ``"error"``.
        - ``final_text``: the ``text`` of every ``{"type": "text"}`` part of the
          last assistant message's ``content``, in order, joined with one
          newline character; ``""`` when there is none.
        - ``error``: the last assistant message's ``errorMessage`` when it is a
          non-empty string, else ``None``.

        An ``agent_end`` whose ``messages`` holds no assistant message gives
        ``completed`` false, ``final_text`` ``""``, and ``error`` ``None``.
        With no ``agent_end`` event (empty stdout included): ``completed`` is
        false, ``final_text`` is ``""``, and ``error`` is ``NO_AGENT_END``.
        """
        raise NotImplementedError
