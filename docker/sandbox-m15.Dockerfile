FROM python:3.14-slim

# Separate pinned sandbox image for Mission 15 multi-repository benchmark
# (itsdangerous, more-itertools, tomli). Leaves historical sandbox.Dockerfile
# and sandbox-pypa.Dockerfile untouched.
RUN pip install --no-cache-dir --root-user-action=ignore \
    pytest==9.2.0 \
    iniconfig==2.3.1 \
    pluggy==1.7.0 \
    Pygments==2.21.1 \
    freezegun==1.5.5 \
    python-dateutil==4.0.0 \
    tzdata==2026.6

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=0

USER 65534:65534
WORKDIR /workspace
