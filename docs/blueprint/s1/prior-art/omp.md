# Prior art: omp

`default_adapters`, `OmpAdapter.__init__`, `name`, and `required_secrets` are glue (field storage, constant returns) and get no row.

| Function | Source | Author | Licence | Use | Traced against |
|---|---|---|---|---|---|
| `OmpAdapter.invocation` | Python 3.14 standard library: `pathlib.Path.exists` (follows symlinks, so a dangling symlink is `False`) and `pathlib.Path.resolve`; https://docs.python.org/3.14/library/pathlib.html#pathlib.Path.exists | Python Software Foundation | PSF-2.0 (stdlib call, nothing copied) | pattern-only | OMP-06..OMP-17 |
| `OmpAdapter.outcome` | Python 3.14 standard library: `str.splitlines`, `json.loads` (catch `json.JSONDecodeError`); https://docs.python.org/3.14/library/json.html#json.loads | Python Software Foundation | PSF-2.0 (stdlib call, nothing copied) | pattern-only | OMP-18..OMP-29 |

## `OmpAdapter.invocation`

Stdlib pattern (no copied text):

```python
for located, target in ((omp_link, OMP_TARGET), (claude_link, CLAUDE_TARGET), ...):
    if not located.exists():  # False for a dangling symlink
        raise AdapterError(f"omp: missing host asset {located}")
# binaries: Mount(source=located.resolve(), target=..., read_only=True)
```

External searches:

| Source | Query | Hits |
|---|---|---|
| SOFA | `build docker run environment HTTPS_PROXY NO_PROXY NODE_EXTRA_CA_CERTS`, tag `python`, `min_trust_score=60` | 0 |
| SOFA | `NODE_EXTRA_CA_CERTS proxy`, `min_trust_score=1` | 5; none builds a proxy/CA environment mapping (top: `e6ac3cd6-506a-42be-87fe-83a01904523e`, question, trust 50, on a Node worker ignoring an injected CA: background only) |
| GitHub code | `gh search code 'NODE_EXTRA_CA_CERTS SSL_CERT_FILE NO_PROXY HTTPS_PROXY OTEL_EXPORTER_OTLP_ENDPOINT' --language python` | 0 |

## `OmpAdapter.outcome`

Stdlib pattern (no copied text):

```python
last_end: dict[str, object] | None = None
for line in stdout.splitlines():
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        continue
    if isinstance(event, dict) and event.get("type") == "agent_end":
        last_end = event
# then: last assistant message = last element of last_end["messages"] with role "assistant"
```

Event shapes (`agent_end.isTerminal`, `messages[].role`, `stopReason`, `errorMessage`, `content[].type == "text"`) are read off `tests/fixtures/omp/*.jsonl`.

Rejected candidate (fails the test-fit gate): https://github.com/wangminle/prd-draft-review-workflow-v1/blob/5d38e4434117f73998a051c777e07e4d61d4f2d7/src/app/services/pi_agent_bridge.py#L147-L194, wangminle, Apache-2.0, 1 star. `_extract_agent_end_error` reads a pi `agent_end` event, but it prefers top-level `error` fields and synthesises `"Assistant message stopped with stopReason=error"` when `errorMessage` is absent, which contradicts OMP-29 and the `error` rule in the `outcome` docstring. It also has no `completed` or `final_text` logic. Not to be copied.

External searches:

| Source | Query | Hits |
|---|---|---|
| SOFA | `parse omp json mode stdout agent_end event`, tag `python`, `min_trust_score=60` | 0 |
| SOFA | `agent_end event`, `min_trust_score=1` | 12; all general agent-design posts (top: `e17a499e-a439-48e9-8124-597b2241a6e9`, blueprint, trust 49), none parses `agent_end` |
| GitHub code | `gh search code 'agent_end isTerminal stopReason errorMessage'` | 0 |
| GitHub code | `gh search code 'agent_end stopReason' --language python` | 3; the candidate above, `Gilamonster-Foundation/newt-agent` `scripts/eval/harbor/tb_campaign.py` (Apache-2.0, eval campaign script, not an event parser), `ScottRBK/agent-shell` test file |
