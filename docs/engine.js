// Replays every week of the real log under a redesign and reports person hours, agent work and risk.
// Works in the browser (window.Redesign) and in Node (require).
(function (root) {
  "use strict";

  function sum(a) { let s = 0; for (const v of a) s += v; return s; }
  function median(a) { const b = a.slice().sort((x, y) => x - y); const m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; }

  // cfg: { assign: {stepKey: bool}, review: 0..1, clearShare: 0..0.5, spot: 0..1 }
  //  review     share of today's hands-on time a person still spends approving an agent's draft
  //  clearShare share of a scored step's items the agent finishes alone (the lowest-risk ones)
  //  spot       share of the agent's finished items a person still checks in full
  function scenario(data, cfg, mode) {
    const n = data.weeks.length;
    const hours = data.other_hours.slice();
    let agentItems = 0, heldItems = 0, cleared = 0, wrong = 0, caught = 0;
    const wrongBy = {};
    const perStep = [];
    for (const s of data.steps) {
      const on = !!cfg.assign[s.key];
      let stepHours = 0;
      for (let w = 0; w < n; w++) {
        let h = s.hours[w];
        if (on && mode === "draft") {
          h = s.hours[w] * cfg.review;
          agentItems += s.items[w];
        } else if (on && mode === "clear" && s.scored) {
          const cut = Math.round(cfg.clearShare * data.buckets);
          h = 0;
          for (let b = 0; b < data.buckets; b++) {
            const bi = s.bucket_items[w][b], bh = s.bucket_hours[w][b], bb = s.bucket_bad[w][b];
            if (b < cut) {
              h += bh * cfg.spot;
              agentItems += bi; cleared += bi;
              wrong += bb * (1 - cfg.spot); caught += bb * cfg.spot;
              wrongBy[s.key] = (wrongBy[s.key] || 0) + bb * (1 - cfg.spot);
            } else {
              // held for the team: the agent still drafts, a person reviews and decides
              h += bh * cfg.review; heldItems += bi; agentItems += bi;
            }
          }
        } else if (on && mode === "clear") {
          // no way to score these items from the log, so the agent drafts and a person approves
          h = s.hours[w] * cfg.review;
          agentItems += s.items[w];
        }
        hours[w] += h;
        stepHours += h;
      }
      perStep.push({ key: s.key, hoursPerWeek: stepHours / n });
    }
    for (const k in wrongBy) wrongBy[k] /= n;
    return { hours, perStep, wrongBy, agentItems: agentItems / n, heldItems: heldItems / n,
             cleared: cleared / n, wrong: wrong / n, caught: caught / n,
             wrongRate: cleared ? wrong / cleared : 0 };
  }

  function run(data, cfg) {
    const n = data.weeks.length;
    const today = scenario(data, { assign: {} }, "today");
    const usual = median(today.hours);
    const line = usual * 1.1;
    const out = { usualHours: usual, surgeLine: line, weeks: n };
    for (const [name, mode] of [["today", "today"], ["draft", "draft"], ["clear", "clear"]]) {
      const r = mode === "today" ? today : scenario(data, cfg, mode);
      r.hoursPerWeek = sum(r.hours) / n;
      r.savedPerWeek = sum(today.hours) / n - r.hoursPerWeek;
      r.savedShare = r.savedPerWeek / (sum(today.hours) / n);
      r.surgeWeeks = r.hours.filter((h) => h > line).length;
      r.peakWeek = Math.max(...r.hours);
      out[name] = r;
    }
    return out;
  }

  const api = { run, scenario, median };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Redesign = api;
})(typeof window !== "undefined" ? window : globalThis);
