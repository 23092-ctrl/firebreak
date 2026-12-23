"""S2c: live proposal timing/quality with the compact prompt (schema drift, rejected-attempt feedback)."""
import time
from firebreak.runtime import Environment, Spec, sweep
from firebreak.traffic import Background
from firebreak.agents import Context, Diagnosis, Hypothesis
from firebreak.open_agent import OpenModelAgent
from firebreak import digest
env = Environment("probe-prod", 18710); env.destroy(); env.up({"inventory": Spec("inventory", "v1"), "checkout": Spec("checkout", "v1", {"INV_TIMEOUT": "1.0"})})
bg = Background(18710).start(); time.sleep(3); t = time.time(); env.deploy(Spec("inventory", "v2"), reason="x", actor="other-team"); time.sleep(6)
try:
    ctx = Context(env, t); ctx.digest = digest.build(ctx)
    ag = OpenModelAgent(); dx = Diagnosis(outcome="ROOT_CAUSE_IDENTIFIED", hypotheses=[Hypothesis(category="dependency_contract_change", service="inventory", summary="renamed qty")])
    for i in range(3):
        t0 = time.time(); p = ag.propose(ctx, dx)
        print(f"propose {i}: {time.time()-t0:.1f}s -> {p.action if p else None} degraded={ag.usage['degraded']}", flush=True)
        ctx.attempts.append(dict(action=p.action if p else None, gate="REJECT", reasons=["inventory is owned by another team"] if p and p.action.get("service") == "inventory" else ["shadow replay: still failing"]))
finally:
    bg.stop(); env.destroy(); sweep("fb-probe-")
