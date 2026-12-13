FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp GIT_TERMINAL_PROMPT=0 \
    GIT_SSH_COMMAND="ssh -i /keys/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/keys/known_hosts -o ConnectTimeout=8"
ARG ROMA_UID=1000
RUN getent passwd "$ROMA_UID" || useradd -M -u "$ROMA_UID" -d /tmp roma
COPY --chmod=644 gateway.py /opt/gateway.py
USER ${ROMA_UID}
CMD ["python", "-u", "/opt/gateway.py"]
