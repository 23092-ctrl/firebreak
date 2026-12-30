FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FIREBREAK_JUDGE_HOST=0.0.0.0 \
    PORT=7860

WORKDIR /app

RUN pip install --no-cache-dir fastapi==0.168.4 uvicorn==0.58.0

COPY firebreak/__init__.py firebreak/analyze.py firebreak/evidence.py firebreak/judge.py ./firebreak/
COPY web/judge.html web/workflow.html web/mission15.html web/agentic.html web/playground.html web/ai-repair.html web/compare.html web/traces.html web/repo.html web/app.js ./web/

COPY results/run8/bench.jsonl results/run8/manifest.json results/run8/chain_audit.json ./results/run8/
COPY results/run8/bench_incidents/firebreak-*.db ./results/run8/bench_incidents/
COPY results/compare/latest.json ./results/compare/
COPY results/repo_guard/latest.json ./results/repo_guard/
COPY results/repo_guard_llm/latest.json ./results/repo_guard_llm/
COPY results/mission12_big_pickle_trial/opencode_model_provenance.json results/mission12_big_pickle_trial/inventory.json ./results/mission12_big_pickle_trial/
COPY results/mission12_big_pickle_trial/attempt-1/attempt_result.json results/mission12_big_pickle_trial/attempt-1/generation.json results/mission12_big_pickle_trial/attempt-1/response_metadata.json results/mission12_big_pickle_trial/attempt-1/generated.patch ./results/mission12_big_pickle_trial/attempt-1/
COPY results/mission12_big_pickle_trial/attempt-2/attempt_result.json results/mission12_big_pickle_trial/attempt-2/generation.json results/mission12_big_pickle_trial/attempt-2/response_metadata.json results/mission12_big_pickle_trial/attempt-2/generated.patch ./results/mission12_big_pickle_trial/attempt-2/
COPY results/mission13_big_pickle_targets/specifier_arbitrary_spaced/inventory.json ./results/mission13_big_pickle_targets/specifier_arbitrary_spaced/
COPY results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-1/attempt_result.json results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-1/response_metadata.json ./results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-1/
COPY results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-2/attempt_result.json results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-2/generation.json results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-2/response_metadata.json results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-2/generated.patch ./results/mission13_big_pickle_targets/specifier_arbitrary_spaced/attempt-2/
COPY results/mission13_big_pickle_targets/metadata_utf8_charset/inventory.json ./results/mission13_big_pickle_targets/metadata_utf8_charset/
COPY results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/attempt_result.json results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/generation.json results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/response_metadata.json results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/generated.patch ./results/mission13_big_pickle_targets/metadata_utf8_charset/attempt-1/
COPY results/mission14_evidence_closure/summary.json ./results/mission14_evidence_closure/
COPY results/mission14_evidence_closure/wheel_name_newline/result.json ./results/mission14_evidence_closure/wheel_name_newline/
COPY results/mission14_evidence_closure/metadata_utf8_charset/result.json ./results/mission14_evidence_closure/metadata_utf8_charset/
COPY results/council/bench.jsonl results/council/manifest.json ./results/council/
COPY results/council/bench_incidents/council-*.db ./results/council/bench_incidents/
COPY results/routed/bench.jsonl results/routed/manifest.json ./results/routed/
COPY results/routed/bench_incidents/routed-*.db ./results/routed/bench_incidents/
COPY results/mission15/ ./results/mission15/
COPY results/agentic_repair/latest.json ./results/agentic_repair/
COPY results/agentic_repair/run/baseline.json results/agentic_repair/run/state.json ./results/agentic_repair/run/
COPY results/agentic_repair/run/handoffs/ ./results/agentic_repair/run/handoffs/
COPY results/agentic_repair/run/patches/ ./results/agentic_repair/run/patches/
COPY results/agentic_repair/run/tests/ ./results/agentic_repair/run/tests/
COPY results/agentic_repair/run/gate/gate_result.json ./results/agentic_repair/run/gate/
COPY results/agentic_repair/runner/state.json results/agentic_repair/runner/trace.jsonl ./results/agentic_repair/runner/
COPY results/agentic_repair/runner/calls/ ./results/agentic_repair/runner/calls/
COPY results/agentic_repair_suite/ ./results/agentic_repair_suite/

USER 65534:65534

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import os, urllib.request; port = os.environ.get('PORT', '7860'); urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz', timeout=2)"]

CMD ["python", "-m", "firebreak.judge"]
