"""Every exception the bench raises.

The CLI catches ``BenchError``, prints one ``bench: <message>`` error line to
stderr, after any progress lines, and exits 1. Unit 01 writes this file in
full; it is frozen after Unit 01 lands.
"""


class BenchError(Exception):
    """Base class for every error the CLI reports as one error line."""


class ConfigError(BenchError):
    """The host environment or repository assets are unusable."""


class MissingSecretError(ConfigError):
    """A required secret is absent from the host environment.

    The message names the variable and never contains a value.
    """

    def __init__(self, name: str) -> None:
        super().__init__(f"missing secret {name}: export it from your secret store")
        self.name = name


class CatalogError(BenchError):
    """A Probe definition is missing, malformed, or inconsistent."""


class SandboxError(BenchError):
    """A Docker operation failed."""


class AdapterError(BenchError):
    """A Harness Adapter cannot build an invocation on this host."""


class TelemetryError(BenchError):
    """A Run's telemetry file cannot be read."""


class ReportError(BenchError):
    """A Run's files, a run record, or the Suite report cannot be read or written.

    Also raised when a run record is malformed.
    """
