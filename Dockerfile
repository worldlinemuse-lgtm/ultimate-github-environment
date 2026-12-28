ARG BASE=debian:bookworm-slim
FROM ${BASE}
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 git ca-certificates openssh-client curl unzip libfontconfig1 libx11-6 libxcursor1 libxi6 libxinerama1 libxrandr2 libgl1 libxrender1 libxext6 libxkbcommon0 && rm -rf /var/lib/apt/lists/*
COPY scripts/install-godot.sh /tmp/install-godot.sh
RUN sh /tmp/install-godot.sh && rm /tmp/install-godot.sh
RUN useradd -m -s /bin/bash toollab
WORKDIR /workspaces/toollab
COPY --chown=toollab:toollab native/ native/
COPY --chown=toollab:toollab demo/ demo/
COPY --chown=toollab:toollab web/ web/
COPY --chown=toollab:toollab expansions/ expansions/
USER toollab
RUN godot --headless --path demo --quit-after 3 | grep AI_TOOLLAB_GODOT_READY
CMD ["python3","native/server.py","--workspace",".","--no-browser"]
