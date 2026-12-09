// Runs the scenarios the plan quotes and writes results/summary.json.
//   node scripts/report.js docs/data.json results/summary.json
const fs = require("fs");
const { run } = require("../sim/engine.js");
const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const ALL = Object.fromEntries(data.steps.map((s) => [s.key, s.key !== "W_Handle leads"]));
const DOCS = { "W_Validate application": true, "W_Call incomplete files": true };
const cases = {
  default_all4: { assign: ALL, review: 0.5, clearShare: 0.2, spot: 0.1 },
  docs_only: { assign: DOCS, review: 0.5, clearShare: 0.2, spot: 0.1 },
  docs_only_review30: { assign: DOCS, review: 0.3, clearShare: 0.2, spot: 0.1 },
  docs_only_clear10: { assign: DOCS, review: 0.5, clearShare: 0.1, spot: 0.1 },
};
const out = { facts: data.facts, model: data.model, scenarios: {} };
const r2 = (v) => Math.round(v * 100) / 100;
for (const [name, cfg] of Object.entries(cases)) {
  const r = run(data, cfg);
  const pick = (x) => ({ hoursPerWeek: r2(x.hoursPerWeek), savedPerWeek: r2(x.savedPerWeek), savedShare: r2(x.savedShare),
    surgeWeeks: x.surgeWeeks, peakWeek: r2(x.peakWeek), wrongBy: Object.fromEntries(Object.entries(x.wrongBy || {}).map(([k, v]) => [k, r2(v)])), agentItemsPerWeek: r2(x.agentItems), heldPerWeek: r2(x.heldItems),
    clearedPerWeek: r2(x.cleared), wrongPerWeek: r2(x.wrong), wrongRate: r2(x.wrongRate) });
  out.scenarios[name] = { cfg: { ...cfg, assign: Object.keys(cfg.assign).filter((k) => cfg.assign[k]) },
    usualHours: r2(r.usualHours), weeks: r.weeks, today: pick(r.today), draft: pick(r.draft), clear: pick(r.clear) };
}
fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 1));
console.log(JSON.stringify(out.scenarios, null, 1));
