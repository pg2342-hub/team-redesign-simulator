(async function () {
  "use strict";
  const data = await (await fetch("data.json")).json();
  const $ = (id) => document.getElementById(id);
  const fmt = (v, d = 0) => v.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
  const pct = (v) => fmt(v * 100) + "%";
  const avg = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const DEFAULT = new Set(["W_Validate application", "W_Call incomplete files"]);

  // step list
  $("steps").innerHTML = data.steps.map((s) => `<li><label><input type="checkbox" value="${s.key}" ${DEFAULT.has(s.key) ? "checked" : ""}>
    <b>${s.label}</b><span class="hrs">${fmt(avg(s.hours))} h · ${fmt(avg(s.items))} items</span><small>${s.desc}</small></label></li>`).join("");

  // facts
  const f = data.facts;
  $("facts").innerHTML = [
    [pct(f.apps_with_missing_docs_share), `of ${fmt(f.applications)} applications needed at least one call for missing documents`],
    [`${f.funded_days_with_loop} vs ${f.funded_days_without_loop}`, "median days to a funded loan with and without that loop"],
    [pct(f.missing_doc_share), `of ${fmt(f.hands_on_hours)} logged working hours went to calls for missing documents`],
  ].map(([b, s]) => `<div><b>${b}</b><span>${s}</span></div>`).join("");

  // why clearing is unsafe
  const mv = data.model["W_Validate application"];
  $("safep").innerHTML = `The model can rank document checks by risk (AUC ${fmt(mv.auc, 2)}), but not well enough to skip a person. In the real log, ${pct(mv.base_rate)} of checks were followed by a call for missing documents. Even the safest tenth the model could pick came back incomplete ${pct(mv.clear_curve[0].wrong_rate)} of the time. The fields in this log could not separate a complete file from an incomplete one; that likely takes reading the documents.`;
  $("auc2").textContent = fmt(data.model["W_Call incomplete files"].auc, 2);
  $("curve").querySelector("tbody").innerHTML = mv.clear_curve.map((r) =>
    `<tr><td>Safest ${pct(r.clear_share)}</td><td class="n">${fmt(r.cleared)}</td><td class="n">${fmt(r.wrong)} (${pct(r.wrong_rate)})</td></tr>`).join("");

  function cfg() {
    const assign = {};
    document.querySelectorAll("#steps input").forEach((i) => (assign[i.value] = i.checked));
    return { assign, review: +$("review").value / 100, clearShare: +$("clear").value / 100, spot: 0.1 };
  }

  function col(title, r, kind, c) {
    const rows = [
      ["Working hours saved", kind === "today" ? "none" : `${fmt(r.savedPerWeek)} h (${pct(r.savedShare)})`],
      ["Busiest week", `${fmt(r.peakWeek)} h`],
    ];
    if (kind !== "today") rows.push(["Items the agent drafts or finishes, a week", fmt(r.agentItems)]);
    if (kind === "clear") rows.push(["Finished alone, a week", fmt(r.cleared)],
      ["Incomplete files it passes", fmt(r.wrongBy["W_Validate application"] || 0)],
      ["Requests that needed a repeat", fmt(r.wrongBy["W_Call incomplete files"] || 0)]);
    let flag = "";
    if (kind === "draft") flag = `<span class="flag ok">A person approves every case</span>`;
    if (kind === "clear") {
      const extra = r.savedPerWeek - lastRun.draft.savedPerWeek;
      if (r.wrong < 0.5) flag = `<span class="flag ok">Nothing finished alone</span>`;
      else if (extra < 1) flag = `<span class="flag risk">No time saved over drafting, ${fmt(r.wrong)} items a week come back</span>`;
      else flag = `<span class="flag risk">${fmt(extra)} more hours a week, ${fmt(r.wrong)} items a week come back</span>`;
    }
    return `<div class="col"><h3>${title}</h3><div class="big">${fmt(r.hoursPerWeek)}<small>h a week</small></div>
      <div class="kvs">${rows.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join("")}</div>${flag}</div>`;
  }

  function chart(r) {
    const W = 720, H = 230, L = 40, R = 10, T = 14, B = 26;
    const n = r.today.hours.length;
    const max = Math.max(...r.today.hours) * 1.08;
    const x = (i) => L + (i * (W - L - R)) / (n - 1);
    const y = (v) => T + (H - T - B) * (1 - v / max);
    const path = (a) => a.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
    let g = "";
    for (let v = 0; v <= max; v += 100) g += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--rule-soft)"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
    data.weeks.forEach((d, i) => { if (d.slice(8) <= "07") g += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${new Date(d + "T00:00:00Z").toLocaleString("en-US", { month: "short", timeZone: "UTC" })}</text>`; });
    g += `<line x1="${L}" x2="${W - R}" y1="${y(r.usualHours)}" y2="${y(r.usualHours)}" stroke="var(--ink-2)" stroke-dasharray="2 4"/>`;
    g += `<path d="${path(r.today.hours)}" fill="none" stroke="var(--ink)" stroke-width="2"/>`;
    g += `<path d="${path(r.draft.hours)}" fill="none" stroke="var(--green)" stroke-width="2"/>`;
    g += `<path d="${path(r.clear.hours)}" fill="none" stroke="var(--green-deep)" stroke-width="2" stroke-dasharray="6 4"/>`;
    $("chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Logged working hours each week, today and under both designs">${g}</svg>
      <div class="keys"><span><i style="border-color:var(--ink)"></i>Today</span><span><i style="border-color:var(--green)"></i>Agent drafts, person approves</span><span><i style="border-color:var(--green-deep);border-top-style:dashed"></i>Agent finishes lowest-risk cases</span><span><i style="border-color:var(--ink-2);border-top-style:dotted"></i>Today's usual week</span></div>`;
  }

  let lastRun;
  function render() {
    const c = cfg();
    $("reviewv").textContent = pct(c.review);
    $("clearv").textContent = pct(c.clearShare);
    lastRun = Redesign.run(data, c);
    const on = data.steps.filter((s) => c.assign[s.key]).length;
    $("ohsub").textContent = on ? `Logged working time in an average week, ${lastRun.weeks} real weeks of 2016 replayed.`
      : "No steps handed over yet. Tick a step to see the redesign.";
    $("cols").innerHTML = col("Today", lastRun.today, "today", c) +
      col("Agent drafts, a person approves every case", lastRun.draft, "draft", c) +
      col("Agent finishes the lowest-risk cases, drafts the rest", lastRun.clear, "clear", c);
    chart(lastRun);
  }
  document.querySelectorAll("#steps input, #review, #clear").forEach((el) => el.addEventListener("input", render));
  render();
})();
