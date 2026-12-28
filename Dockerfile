ARG BASE=debian:bookworm-slim
FROM node:24-bookworm-slim AS node_runtime
FROM ${BASE} AS runtime
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 python3-venv git ca-certificates openssh-client curl unzip libfontconfig1 libx11-6 libxcursor1 libxi6 libxinerama1 libxrandr2 libgl1 libxrender1 libxext6 libxkbcommon0 libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=node_runtime /usr/local/bin/node /usr/local/bin/node
COPY scripts/install-godot.sh /tmp/install-godot.sh
RUN sh /tmp/install-godot.sh && rm /tmp/install-godot.sh
RUN useradd -m -s /bin/bash toollab
WORKDIR /workspaces/toollab
COPY --chown=toollab:toollab native/ native/
COPY --chown=toollab:toollab demo/ demo/
COPY --chown=toollab:toollab web/ web/
COPY --chown=toollab:toollab expansions/ expansions/
COPY --chown=toollab:toollab scripts/ scripts/
RUN chown toollab:toollab /workspaces/toollab
USER toollab
RUN godot --headless --path demo --quit-after 3 | grep AI_TOOLLAB_GODOT_READY
RUN node --version && python3 --version
CMD ["python3","native/server.py","--workspace",".","--no-browser"]

FROM runtime AS test
USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
RUN python3 -m venv /opt/testenv && /opt/testenv/bin/pip install playwright==1.55.0 && /opt/testenv/bin/playwright install --with-deps chromium && apt-get install -y --no-install-recommends xauth libgl1-mesa-dri && apt-get clean && rm -rf /var/lib/apt/lists/*
ENV PATH="/opt/testenv/bin:${PATH}"
USER toollab

FROM runtime AS default
