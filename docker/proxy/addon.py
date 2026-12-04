"""mitmproxy addon: append one JSON line per response to ``/out/egress.jsonl``."""

import json
import time

from mitmproxy import http

EGRESS_LOG = "/out/egress.jsonl"


def response(flow: http.HTTPFlow) -> None:
    """Record the request's method and URL and the response status."""
    if flow.response is None:
        return
    line = json.dumps(
        {
            "ts": time.time(),
            "method": flow.request.method,
            "url": flow.request.pretty_url,
            "status": flow.response.status_code,
        }
    )
    with open(EGRESS_LOG, "a", encoding="utf-8") as out:
        out.write(line + "\n")
