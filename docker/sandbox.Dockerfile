FROM python:3.14-slim
RUN pip install --no-cache-dir pytest==9.2.0
USER 65534:65534
WORKDIR /workspace
