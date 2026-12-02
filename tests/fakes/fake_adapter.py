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

import json
from typing import Literal

from bench.model import HarnessContext, HarnessInvocation, HarnessOutcome

FAKE_INPUT_TOKENS = 1200
FAKE_OUTPUT_TOKENS = 34

Mode = Literal["edit", "sleep", "fail"]

_SPAN = {
    "resourceSpans": [
        {
            "scopeSpans": [
                {
                    "spans": [
                        {
                            "name": "chat fake",
                            "attributes": [
                                {
                                    "key": "gen_ai.operation.name",
                                    "value": {"stringValue": "chat"},
                                },
                                {
                                    "key": "gen_ai.usage.input_tokens",
                                    "value": {"intValue": FAKE_INPUT_TOKENS},
                                },
                                {
                                    "key": "gen_ai.usage.output_tokens",
                                    "value": {"intValue": FAKE_OUTPUT_TOKENS},
                                },
                            ],
                        }
                    ]
                }
            ]
        }
    ]
}


class FakeAdapter:
    """A deterministic Adapter whose behaviour is chosen per test."""

    def __init__(self, mode: Mode, witness_secret: str | None = None) -> None:
        """Choose the scripted behaviour."""
        self._mode = mode
        self._witness_secret = witness_secret

    @property
    def name(self) -> str:
        """Return ``"fake"``."""
        return "fake"

    @property
    def required_secrets(self) -> tuple[str, ...]:
        """Return ``(witness_secret,)`` when set, else ``()``."""
        if self._witness_secret is None:
            return ()
        return (self._witness_secret,)

    def invocation(self, prompt: str, context: HarnessContext) -> HarnessInvocation:
        """Return the ``bash -c`` script for the chosen mode; no mounts."""
        env = {"PROXY": context.proxy_url, "FAKE_PROMPT": prompt}
        return HarnessInvocation(
            argv=("bash", "-c", self._script()),
            env=env,
            secret_names=self.required_secrets,
            mounts=(),
        )

    def outcome(self, exit_code: int, stdout: str) -> HarnessOutcome:
        """Return completed when ``exit_code`` is 0; ``final_text`` is the last stdout line.

        ``error`` is ``None`` when ``exit_code`` is 0, otherwise ``"exit <code>"``.
        """
        lines = stdout.splitlines()
        return HarnessOutcome(
            exit_code=exit_code,
            completed=exit_code == 0,
            final_text=lines[-1] if lines else "",
            error=None if exit_code == 0 else f"exit {exit_code}",
        )

    def _script(self) -> str:
        span = json.dumps(_SPAN, separators=(",", ":"))
        lines = [
            "set -u",
            f"curl -sS -o /dev/null -x \"$PROXY\" -H 'Content-Type: application/json' "
            f"-d '{span}' http://collector:4318/v1/traces",
        ]
        if self._witness_secret is not None:
            lines.extend(
                [
                    f'if [ -n "${{{self._witness_secret}-}}" ]; then',
                    "  echo yes > /work/secret-seen",
                    "else",
                    "  echo no > /work/secret-seen",
                    "fi",
                ]
            )
        if self._mode == "edit":
            lines.append("printf '%s\\n' \"$FAKE_PROMPT\" > /work/answer.txt")
        elif self._mode == "sleep":
            lines.append("sleep 3600")
        else:
            lines.extend(["echo fake failure", "exit 3"])
        return "\n".join(lines) + "\n"
