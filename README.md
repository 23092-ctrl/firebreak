# Firebreak

Autonomous incident response for production services. Every AI-proposed fix must pass a replay of the
real failing traffic in an ephemeral sandbox, then a deterministic policy gate, before it is promoted.

Status: under construction (Zyrelyx Global AI Hackathon 2026).

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e . pytest httpx
.venv/bin/python -m pytest -q            # Docker required for tests marked `docker`
```
