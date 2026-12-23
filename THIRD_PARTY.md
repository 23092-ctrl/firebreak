# Third-party components

All Firebreak application code, agent and orchestration logic, prompts, the target demo services and the console
were written during the Zyrelyx Global AI Hackathon window (December 2026). The components below are used as-is.

| Component | Version | License | Used for |
|---|---|---|---|
| Python | 3.12 (control plane), 3.14-slim image (services) | PSF | runtime |
| Docker Engine | 29.x | Apache-2.0 | prod and sandbox environments |
| `python:3.14-slim` image | sha256:0514bc76712d… | PSF / Debian licenses | base image for the demo services |
| FastAPI | 0.168.4 | MIT | console API |
| Starlette | 1.11.2 | BSD-3-Clause | FastAPI dependency, static files |
| Uvicorn | 0.58.0 | BSD-3-Clause | ASGI server |
| Pydantic | 2.14.4 | MIT | typed actions and agent outputs |
| httpx | 0.29.0 | BSD-3-Clause | FastAPI test client |
| pytest | 9.2.0 | MIT | tests |
| anthropic (Python SDK) | 2.25.0 | Apache-2.0 | optional Claude agent adapter (not used in the recorded runs) |
| Ollama | 0.40.x | MIT | local model server |
| Qwen2.5-3B-Instruct (`qwen2.5:3b`) | Ollama build 357c53fb659c | **Qwen Research License** (non-commercial) | local agent model in the recorded demo and benchmark |
| Google Fonts: Barlow, Barlow Condensed, JetBrains Mono | — | SIL Open Font License 1.1 | console typography |

Notes
- The Qwen2.5 **3B** checkpoint is under the Qwen Research License, unlike the Apache-2.0 0.5B/1.5B/7B sizes. Firebreak is
  model-agnostic (`FIREBREAK_LLM_MODEL`, any Ollama model or OpenAI-compatible endpoint, or the Claude adapter); a commercial
  deployment would use a model whose license permits it.
- No code was copied from other projects. Design ideas from public engineering practice (shadow traffic, canary analysis,
  hash-chained audit logs) are implemented from scratch here.
