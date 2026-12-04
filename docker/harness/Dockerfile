FROM debian:trixie-20261123-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git curl jq python3 bash \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 1000 bench \
    && useradd --uid 1000 --gid 1000 --home-dir /home/bench --create-home --shell /bin/bash bench

USER bench
WORKDIR /home/bench
