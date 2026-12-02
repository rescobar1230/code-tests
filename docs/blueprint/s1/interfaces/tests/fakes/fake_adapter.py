"""Scripted stand-in Harness for tests; needs no model and no internet.

Its invocation runs ``bash -c`` in the Harness image. Every mode first sends
one request through the proxy (``curl -x $PROXY http://collector:4318/v1/traces``)
carrying one OTLP JSON span named ``chat fake`` with ``gen_ai.operation.name``
``chat``, ``gen_ai.usage.input_tokens`` ``FAKE_INPUT_TOKENS`` and
``gen_ai.usage.output_tokens`` ``FAKE_OUTPUT_TOKENS``; so each Run yields one
egress record and ``FAKE_INPUT_TOKENS + FAKE_OUTPUT_TOKENS`` tokens. Then:

- ``edit``: writes the prompt text, plus a newline, to ``/work/answer.txt`` and exits 0;
- ``sleep``: sleeps 3600 s;
- ``fail``: prints ``fake failure`` to stdout and exits 3.

When ``witness_secret`` is set, the script also writes ``yes`` or ``no`` to
``/work/secret-seen`` according to whether that variable is non-empty inside
the container, and lists it in ``required_secrets``.
"""

from __future__ import annotations

from typing import Literal

from bench.model import HarnessContext, HarnessInvocation, HarnessOutcome

FAKE_INPUT_TOKENS = 1200
FAKE_OUTPUT_TOKENS = 34

Mode = Literal["edit", "sleep", "fail"]


class FakeAdapter:
    """A deterministic Adapter whose behaviour is chosen per test."""

    def __init__(self, mode: Mode, witness_secret: str | None = None) -> None:
        """Choose the scripted behaviour."""
        raise NotImplementedError

    @property
    def name(self) -> str:
        """Return ``"fake"``."""
        raise NotImplementedError

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return ``(witness_secret,)`` when set, else ``()``."""
        raise NotImplementedError

    def invocation(self, prompt: str, context: HarnessContext) -> HarnessInvocation:
        """Return the ``bash -c`` script for the chosen mode; no mounts."""
        raise NotImplementedError

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Return completed when ``exit_code`` is 0; ``final_text`` is the last stdout line.

        ``error`` is ``None`` when ``exit_code`` is 0, otherwise ``"exit <code>"``.
        """
        raise NotImplementedError
