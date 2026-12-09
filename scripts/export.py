"""Pack the scored work items into the small file the simulator page loads.

    python scripts/export.py data/ docs/data.json
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

W0, W1 = 4, 50  # whole weeks with steady arrivals (log starts 2016-01-01, new cases stop at year end)
BUCKETS = 50
STEPS = [
    ("W_Validate application", "Validate application", "Check the customer's documents before the loan is approved"),
    ("W_Complete application", "Complete application", "Finish the application with the customer and send offers"),
    ("W_Call incomplete files", "Call for missing documents", "Contact the customer when the file is incomplete"),
    ("W_Call after offers", "Follow up on offers", "Call the customer after offers go out"),
    ("W_Handle leads", "Handle leads", "Qualify a new lead before it becomes an application"),
]
SCORED = {"W_Validate application", "W_Call incomplete files"}


def main(d: str, out: str):
    d = Path(d)
    w = pd.read_csv(d / "scored.csv")
    c = pd.read_csv(d / "cases.csv")
    w["week"] = (w.ready / 10080).astype(int)
    win = w[(w.week >= W0) & (w.week <= W1)]
    nweeks = W1 - W0 + 1
    epoch = datetime(2016, 1, 1)
    labels = [(epoch + timedelta(weeks=k)).strftime("%Y-%m-%d") for k in range(W0, W1 + 1)]
    steps = []
    for key, label, desc in STEPS:
        x = win[win.type == key]
        hours = np.zeros(nweeks)
        items = np.zeros(nweeks, dtype=int)
        for wk, g in x.groupby("week"):
            hours[wk - W0] = g.touch_min.sum() / 60
            items[wk - W0] = len(g)
        s = {"key": key, "label": label, "desc": desc, "hours": [round(v, 2) for v in hours],
             "items": items.tolist(), "scored": key in SCORED}
        if key in SCORED:
            b = np.minimum((x.pct * BUCKETS).astype(int), BUCKETS - 1)
            cube_items = np.zeros((nweeks, BUCKETS), dtype=int)
            cube_hours = np.zeros((nweeks, BUCKETS))
            cube_bad = np.zeros((nweeks, BUCKETS), dtype=int)
            for (wk, bk), g in x.assign(b=b).groupby(["week", "b"]):
                cube_items[wk - W0, bk] = len(g)
                cube_hours[wk - W0, bk] = g.touch_min.sum() / 60
                cube_bad[wk - W0, bk] = int(g.bad.sum())
            s["bucket_items"] = cube_items.tolist()
            s["bucket_hours"] = [[round(v, 3) for v in r] for r in cube_hours]
            s["bucket_bad"] = cube_bad.tolist()
        steps.append(s)
    other = win[~win.type.isin([k for k, _, _ in STEPS])]
    oh = np.zeros(nweeks)
    for wk, g in other.groupby("week"):
        oh[wk - W0] = g.touch_min.sum() / 60
    # facts over the whole log
    tot = w.touch_min.sum() / 60
    rework = w[(w.type == "W_Call incomplete files")].touch_min.sum() / 60
    c["dur_d"] = (c.closed - c.created) / 1440
    f = c[c.result == "funded"]
    res = w.dropna(subset=["resources"]).resources.str.split("|").explode()
    model = json.loads(Path("results/model.json").read_text())
    data = {
        "source": "BPI Challenge 2017 (4TU.ResearchData, CC BY 4.0), a Dutch bank's loan application log",
        "weeks": labels,
        "other_hours": [round(v, 2) for v in oh],
        "steps": steps,
        "facts": {
            "applications": int(len(c)), "work_items": int(len(w)), "people": int(res.nunique()),
            "hands_on_hours": round(float(tot)), "missing_doc_hours": round(float(rework)),
            "missing_doc_share": round(float(rework / tot), 3),
            "apps_with_missing_docs": int((c.incomplete_calls > 0).sum()),
            "apps_with_missing_docs_share": round(float((c.incomplete_calls > 0).mean()), 3),
            "funded_days_with_loop": round(float(f[f.incomplete_calls > 0].dur_d.median()), 1),
            "funded_days_without_loop": round(float(f[f.incomplete_calls == 0].dur_d.median()), 1),
        },
        "model": model,
        "buckets": BUCKETS,
    }
    Path(out).write_text(json.dumps(data, separators=(",", ":")))
    print(Path(out).stat().st_size, "bytes", data["facts"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
