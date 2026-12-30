FROM python:3.14-slim

# Separate pinned sandbox image for Mission 14 full pypa/packaging suite closure.
# Leaves historical docker/sandbox.Dockerfile (pytest==9.2.0 only) unchanged.
RUN pip install --no-cache-dir --root-user-action=ignore \
    pytest==9.2.0 \
    iniconfig==2.3.1 \
    pluggy==1.7.0 \
    Pygments==2.21.1 \
    hypothesis==6.179.0 \
    sortedcontainers==2.4.0 \
    pretend==1.0.9 \
    tomli_w==1.2.0 \
    coverage==7.18.1

ENV HYPOTHESIS_STORAGE_DIRECTORY=/tmp/hypothesis \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=0

USER 65534:65534
WORKDIR /workspace
