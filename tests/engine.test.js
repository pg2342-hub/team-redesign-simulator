const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const { run } = require("../sim/engine.js");
const data = JSON.parse(fs.readFileSync(path.join(__dirname, "../docs/data.json"), "utf8"));
const DOCS = { "W_Validate application": true, "W_Call incomplete files": true };
const close = (a, b) => Math.abs(a - b) < 0.01; // bucket hours are rounded to 3 decimals in data.json

test("handing nothing over changes nothing", () => {
  const r = run(data, { assign: {}, review: 0.5, clearShare: 0.3, spot: 0.1 });
  assert.ok(close(r.draft.hoursPerWeek, r.today.hoursPerWeek));
  assert.ok(close(r.clear.hoursPerWeek, r.today.hoursPerWeek));
  assert.equal(r.clear.wrong, 0);
});
test("full approval time saves nothing", () => {
  const r = run(data, { assign: DOCS, review: 1, clearShare: 0, spot: 0.1 });
  assert.ok(close(r.draft.hoursPerWeek, r.today.hoursPerWeek));
});
test("clearing nothing equals drafting everything", () => {
  const r = run(data, { assign: DOCS, review: 0.4, clearShare: 0, spot: 0.1 });
  assert.ok(close(r.clear.hoursPerWeek, r.draft.hoursPerWeek));
  assert.equal(r.clear.cleared, 0);
});
test("clearing more saves more and passes more incomplete files", () => {
  const a = run(data, { assign: DOCS, review: 0.5, clearShare: 0.1, spot: 0.1 });
  const b = run(data, { assign: DOCS, review: 0.5, clearShare: 0.4, spot: 0.1 });
  assert.ok(b.clear.hoursPerWeek < a.clear.hoursPerWeek);
  assert.ok(b.clear.wrong > a.clear.wrong);
});
test("today's hours match the exported step totals", () => {
  const r = run(data, { assign: {} });
  let tot = data.other_hours.reduce((x, y) => x + y, 0);
  for (const s of data.steps) tot += s.hours.reduce((x, y) => x + y, 0);
  assert.ok(Math.abs(r.today.hoursPerWeek * data.weeks.length - tot) < 1e-6);
});
test("bucket cubes add up to step totals", () => {
  for (const s of data.steps.filter((s) => s.scored)) {
    s.items.forEach((n, w) => assert.equal(s.bucket_items[w].reduce((x, y) => x + y, 0), n));
  }
});
