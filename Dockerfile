FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates openssh-client && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 -s /bin/bash toollab && mkdir -p /workspaces/toollab && chown toollab:toollab /workspaces/toollab
WORKDIR /workspaces/toollab
USER toollab
# Godot executable and its platform libraries must be supplied separately (matching version).
