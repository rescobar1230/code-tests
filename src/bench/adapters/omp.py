"""The omp Adapter: headless ``omp -p --mode json`` over the Claude Code subscription."""

from __future__ import annotations

import json
from pathlib import Path

from bench.errors import AdapterError
from bench.model import HarnessContext, HarnessInvocation, HarnessOutcome, Mount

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


def _last_agent_end(stdout: str) -> dict[str, object] | None:
    """Return the last JSON object whose ``type`` is ``agent_end``."""
    last_end: dict[str, object] | None = None
    for line in stdout.split("\n"):
        try:
            event: object = json.loads(line)
        except json.JSONDecodeError, RecursionError:
            continue
        if isinstance(event, dict) and event.get("type") == "agent_end":
            last_end = event
    return last_end


def _last_assistant_message(end: dict[str, object]) -> dict[str, object] | None:
    """Return the last element of ``end["messages"]`` whose role is assistant."""
    messages = end.get("messages")
    assistant: dict[str, object] | None = None
    if isinstance(messages, list):
        for message in messages:
            if isinstance(message, dict) and message.get("role") == "assistant":
                assistant = message
    return assistant


def _final_text(message: dict[str, object]) -> str:
    """Join the text parts of ``message["content"]`` with one newline each."""
    content = message.get("content")
    parts: list[str] = []
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                text = part.get("text")
                if isinstance(text, str):
                    parts.append(text)
    return "\n".join(parts)


class OmpAdapter:
    """Drive omp headlessly inside the Harness container."""

    def __init__(self, host_home: Path, assets_dir: Path) -> None:
        """Locate host assets relative to ``host_home`` and the repository ``assets_dir``.

        Binaries: ``<host_home>/.omp/bin/omp`` and ``<host_home>/.local/bin/claude``
        (symlinks resolved). Extension: ``<host_home>/.omp/agent/extensions/claude-code``.
        Config: ``<assets_dir>/CONFIG_ASSET``. Touches no filesystem: existence
        is checked, and symlinks resolved, by ``invocation``.
        """
        self._omp_path = host_home / ".omp" / "bin" / "omp"
        self._claude_path = host_home / ".local" / "bin" / "claude"
        self._extension_path = host_home / ".omp" / "agent" / "extensions" / "claude-code"
        self._config_path = assets_dir / CONFIG_ASSET

    @property
    def name(self) -> str:
        """Return ``"omp"``."""
        return "omp"

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return ``(OAUTH_SECRET,)``."""
        return (OAUTH_SECRET,)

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
        assets: tuple[tuple[Path, str, bool], ...] = (
            (self._omp_path, OMP_TARGET, True),
            (self._claude_path, CLAUDE_TARGET, True),
            (
                self._extension_path,
                f"{context.home}/.omp/agent/extensions/claude-code",
                False,
            ),
            (self._config_path, f"{context.home}/.omp/agent/config.yml", False),
        )
        mounts: list[Mount] = []
        for located, target, resolve in assets:
            if not located.exists():
                raise AdapterError(f"omp: missing host asset {located}")
            source = located.resolve() if resolve else located
            mounts.append(Mount(source=source, target=target, read_only=True))

        env = {
            "HTTPS_PROXY": context.proxy_url,
            "HTTP_PROXY": context.proxy_url,
            "NO_PROXY": ",".join(context.no_proxy),
            "SSL_CERT_FILE": context.ca_cert_path,
            "NODE_EXTRA_CA_CERTS": context.ca_cert_path,
            "HOME": context.home,
            "OTEL_EXPORTER_OTLP_ENDPOINT": context.otlp_endpoint,
            "OTEL_EXPORTER_OTLP_PROTOCOL": OTEL_PROTOCOL,
            "OTEL_SERVICE_NAME": OTEL_SERVICE_NAME,
        }
        return HarnessInvocation(
            argv=("omp", *OMP_FLAGS, prompt),
            env=env,
            secret_names=(OAUTH_SECRET,),
            mounts=tuple(mounts),
        )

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
        end = _last_agent_end(stdout)
        if end is None:
            return HarnessOutcome(
                exit_code=exit_code,
                completed=False,
                final_text="",
                error=NO_AGENT_END,
            )
        message = _last_assistant_message(end)
        if message is None:
            return HarnessOutcome(
                exit_code=exit_code,
                completed=False,
                final_text="",
                error=None,
            )
        raw_error = message.get("errorMessage")
        error = raw_error if isinstance(raw_error, str) and raw_error else None
        completed = (
            exit_code == 0
            and end.get("isTerminal") is True
            and message.get("stopReason") != "error"
        )
        return HarnessOutcome(
            exit_code=exit_code,
            completed=completed,
            final_text=_final_text(message),
            error=error,
        )
