const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let viewing = null, lastState = null;

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}
const post = (p, body) => api(p, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});

function actionText(a) {
  if (!a) return "";
  if (a.kind === "rollback") return `Roll back ${a.service} to ${a.to_release}`;
  if (a.kind === "set_config") return `Change ${a.service} config: ` + Object.entries(a.changes).map(([k, v]) => `${k}=${v}`).join(", ");
  if (a.kind === "restart") return `Restart ${a.service}`;
  if (a.kind === "code_patch") return `Patch ${a.service} ${a.base_release} (${(a.line_edits || []).length + (a.edits || []).length} line)`;
  return a.kind;
}
const label = {
  ROOT_CAUSE_IDENTIFIED: "root cause identified", AMBIGUOUS: "more than one explanation", INSUFFICIENT_EVIDENCE: "not enough evidence",
  bad_deploy: "bad checkout release", dependency_contract_change: "inventory changed its response format", dependency_latency: "inventory is too slow", unknown: "unknown",
};

function describe(e) {
  switch (e.type) {
    case "state": return ["system", `Now ${e.to.toLowerCase().replaceAll("_", " ")}${e.reason ? ": " + e.reason : ""}`, e.to === "RESOLVED" ? "good" : (e.to === "ESCALATED" || e.to === "FAILED") ? "bad" : ""];
    case "detection": return ["system", `Error budget breached: ${Math.round(100 * (e.slo.error_rate || 0))}% of requests failing, p95 ${e.slo.p95_ms} ms`, "bad"];
    case "traffic_captured": return ["system", `Captured ${e.failing} failing and ${e.regression} working requests for replay`];
    case "digest": {
      const c = e.contract || {}; const bits = [];
      if ((c.missing_keys || []).length) bits.push(`checkout reads ${c.missing_keys.join(", ")} but inventory no longer sends it`);
      if (e.latency && e.latency.probe_exceeds_timeout) bits.push("inventory answers slower than checkout's timeout");
      if ((e.checkout_deploys_in_window || []).length) bits.push(`checkout release ${e.checkout_deploys_in_window.at(-1).release} went out just before`);
      if ((e.dependency_deploys_in_window || []).length) bits.push(`inventory released ${e.dependency_deploys_in_window.at(-1).release}`);
      return ["system", "Facts gathered: " + (bits.join("; ") || "nothing unusual")];
    }
    case "agent_call": return ["agent", `Model ${e.model} answered (${e.phase}) in ${e.seconds} s`];
    case "diagnosis": {
      const h = (e.hypotheses || []).map(x => label[x.category] || x.category).join(" / ") || "none";
      const rej = (e.evidence_check || []).map(x => `"${label[x.category] || x.category}" contradicted by the facts`).join("; ");
      return ["agent", `Diagnosis by ${e.agent}: ${h}${rej ? ". Rejected: " + rej : ""}`, rej ? "" : ""];
    }
    case "proposal": return ["agent", `Proposed: ${actionText(e.action)}${e.rationale ? " (" + e.rationale + ")" : ""}`];
    case "proposal_invalid": return ["gate", `Proposal refused as malformed: ${e.error}`, "bad"];
    case "proposal_error": return ["agent", `Agent error: ${e.error}`, "bad"];
    case "shadow_verdict": {
      const bad = e.checks.filter(c => c.status !== "PASS").map(c => c.detail);
      return ["sandbox", e.passed ? `Replay passed every check (${e.stats.n_failing} failing + ${e.stats.n_regression} working requests, p95 ${e.stats.p95_ms} ms)` : `Replay failed: ${bad.join("; ")}`, e.passed ? "good" : "bad"];
    }
    case "gate": {
      const bad = e.checks.filter(c => c.status === "FAIL" || c.status === "UNVERIFIED").map(c => c.detail);
      const word = {PROMOTE: "allowed the change", REJECT: "blocked the change", AWAIT_APPROVAL: "asked a human to approve"}[e.decision];
      return ["gate", `Gate ${word}${bad.length ? ": " + bad.join("; ") : ""}`, e.decision === "REJECT" ? "bad" : e.decision === "PROMOTE" ? "good" : ""];
    }
    case "approval": return ["gate", e.granted ? `Approved by ${e.operator}` : "Not approved", e.granted ? "good" : "bad"];
    case "recovery": return ["prod", e.recovered ? `Production recovered: ${Math.round(100 * e.error_rate)}% errors, p95 ${e.p95_ms} ms over ${e.n} live requests` : `Not recovered: ${e.reason || Math.round(100 * e.error_rate) + "% errors"}`, e.recovered ? "good" : "bad"];
    case "step": return null;
    default: return ["system", e.type];
  }
}
const whoName = {agent: "Agent", sandbox: "Sandbox", gate: "Gate", prod: "Production", system: "Firebreak"};

function renderChecks(checks) {
  return `<ul class="checks">${checks.map(c => `<li><span class="st ${c.status}">${c.status.toLowerCase()}</span><span>${esc(c.detail)}</span></li>`).join("")}</ul>`;
}

function renderIncident(d) {
  const evs = d.events, t0 = evs[0].ts;
  $("#tl-title").textContent = `Incident ${d.id}`;
  $("#events").innerHTML = evs.map(e => { const x = describe(e); if (!x) return "";
    return `<li><span class="t">+${(e.ts - t0).toFixed(1)}s</span><span class="who ${x[0]}">${whoName[x[0]]}</span><span class="${x[2] || ""}">${esc(x[1])}</span></li>`; }).join("");
  $("#events").scrollTop = 1e9;
  const prop = [...evs].reverse().find(e => e.type === "proposal");
  const sv = [...evs].reverse().find(e => e.type === "shadow_verdict");
  const gate = [...evs].reverse().find(e => e.type === "gate");
  let g = "";
  if (prop) {
    g += `<div class="proposal"><div class="k">Attempt ${prop.attempt}: ${esc(actionText(prop.action))}</div>${prop.rationale ? `<p>${esc(prop.rationale)}</p>` : ""}`;
    if (prop.resolved_edits) g += `<pre class="diff">${prop.resolved_edits.map(x => `<span class="del">- ${esc(x.old.trim())}</span>\n<span class="add">+ ${esc(x.new.trim())}</span>`).join("\n")}</pre>`;
    g += `</div>`;
  }
  const pend = lastState && lastState.pending && lastState.pending.incident === d.id;
  if (pend) g += `<div class="approve"><b>A code change needs your approval.</b> It passed the sandbox replay. Approve to promote it to production.
     <div class="row"><button class="go" id="approve">Approve change</button><button id="decline">Decline</button></div></div>`;
  if (gate) g += `<div class="decision ${gate.decision}">${{PROMOTE: "Allowed", REJECT: "Blocked", AWAIT_APPROVAL: "Waiting for approval"}[gate.decision]}</div>${renderChecks(gate.checks)}`;
  $("#gate").innerHTML = g || `<p class="empty">Waiting for the agent's first proposal.</p>`;
  if (pend) { $("#approve").onclick = () => post(`/api/incidents/${d.id}/approve`); $("#decline").onclick = () => post(`/api/incidents/${d.id}/reject`); }
  $("#sandbox").innerHTML = sv ? `<div class="decision ${sv.passed ? "PROMOTE" : "REJECT"}">${sv.passed ? "Replay passed" : "Replay failed"}</div>
     <p class="sub">Sandbox ${esc(sv.sandbox)} started in ${sv.stats.sandbox_ready_s ?? "?"} s, replayed ${sv.stats.n_failing ?? 0} failing and ${sv.stats.n_regression ?? 0} working requests.</p>${renderChecks(sv.checks)}`
     : `<p class="empty">${prop ? "Replaying captured traffic…" : "Nothing replayed yet."}</p>`;
  $("#head").textContent = d.head;
  $("#verify").className = "verify " + (d.verify.ok ? "ok" : "bad");
  $("#verify").textContent = d.verify.ok ? `Record intact: ${d.verify.n} events verified` : `Record altered at event ${d.verify.index}: ${d.verify.reason}`;
}

function renderChart(ts) {
  const W = 600, H = 150, svg = $("#chart");
  if (!ts.length) { svg.innerHTML = ""; return; }
  const tmin = ts[0].t, tmax = Math.max(ts.at(-1).t, tmin + 1), maxP = Math.max(500, ...ts.map(b => b.p95));
  const x = t => (t - tmin) / (tmax - tmin) * W;
  const err = ts.map(b => `${x(b.t).toFixed(1)},${(H - 6 - (b.err / Math.max(b.n, 1)) * (H - 12)).toFixed(1)}`).join(" ");
  const lat = ts.map(b => `${x(b.t).toFixed(1)},${(H - 6 - (b.p95 / maxP) * (H - 12)).toFixed(1)}`).join(" ");
  const slo = H - 6 - (300 / maxP) * (H - 12);
  svg.innerHTML = `<line x1="0" x2="${W}" y1="${slo}" y2="${slo}" stroke="#2D5FC4" stroke-dasharray="4 4" stroke-width="1" opacity=".5"/>
    <polyline points="${lat}" fill="none" stroke="#2D5FC4" stroke-width="2"/><polyline points="${err}" fill="none" stroke="#C4302B" stroke-width="2.5"/>`;
}

async function tick() {
  try {
    const s = lastState = await api("/api/state");
    const h = $("#health"), slo = s.slo;
    h.className = "health " + (slo.state === "BREACH" ? "breach" : slo.state === "OK" ? "ok" : "wait");
    h.textContent = slo.state === "BREACH" ? `Failing: ${Math.round(100 * slo.error_rate)}% errors, p95 ${slo.p95_ms} ms` :
                    slo.state === "OK" ? `Healthy: ${Math.round(100 * slo.error_rate)}% errors, p95 ${slo.p95_ms} ms` : "Collecting traffic…";
    $("#slo-text").textContent = "dashed line: 300 ms latency objective";
    $("#autopilot").checked = s.autopilot; $("#agent").value = s.agent;
    $("#respond").disabled = s.busy; $("#reset").disabled = s.busy;
    const own = {checkout: "owned by us", inventory: "owned by another team"};
    $("#services").innerHTML = ["checkout", "inventory"].map(k => { const v = s.specs[k] || {};
      const cfg = Object.entries(v.env || {}).map(([a, b]) => `${a}=${b}`).join(" ");
      return `<div class="svc ${String(v.release).includes("-p") ? "changed" : ""}"><div><b>${k}</b> <span class="owner">${own[k]}</span></div>
              <div class="meta">release ${esc(v.release)}${cfg ? "<br>" + esc(cfg) : ""}${k === "inventory" && s.fault.mode ? "<br>degraded: " + esc(s.fault.mode) : ""}</div></div>`; }).join("");
    renderChart(await api("/api/timeseries"));
    const id = viewing || s.active;
    if (id) renderIncident(await api(`/api/incidents/${id}`));
    const past = await api("/api/incidents");
    $("#past").innerHTML = past.slice(0, 8).map(p => `<li data-id="${p.id}">${p.id.slice(4)}: ${p.state.toLowerCase().replaceAll("_", " ")} (${esc(p.agent)})</li>`).join("");
    document.querySelectorAll("#past li").forEach(li => li.onclick = () => { viewing = li.dataset.id === s.active ? null : li.dataset.id; tick(); });
  } catch (err) {
    $("#health").className = "health wait"; $("#health").textContent = "Console offline: " + err.message;
  }
}

document.querySelectorAll("[data-fault]").forEach(b => b.onclick = () => { viewing = null; post(`/api/chaos/${b.dataset.fault}`).catch(e => { $("#health").textContent = "Could not inject: " + e.message; }); });
$("#reset").onclick = () => post("/api/reset").then(() => { viewing = null; tick(); });
$("#respond").onclick = () => { viewing = null; post("/api/respond").catch(e => console.warn(e)); };
$("#autopilot").onchange = e => post("/api/autopilot", {on: e.target.checked});
$("#agent").onchange = e => post("/api/agent", {agent: e.target.value});
tick(); setInterval(tick, 1500);
