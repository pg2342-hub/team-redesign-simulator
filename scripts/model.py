"""Label rework on each work item and score how likely it is to come back, from fields the bank's
systems record when the work arrives.

    python scripts/model.py data/

Reads data/workitems.csv and data/cases.csv, writes data/scored.csv and results/model.json.

Rework labels:
- W_Validate application: the next thing in the file is a call for missing documents
  (the person checking it found it incomplete).
- W_Call incomplete files: after the documents come back and are checked again, another
  call for missing documents follows (the first request did not get everything).
Scores are cross-fitted by month: each month is scored by a model trained on the other months,
so no item is scored by a model that saw it. The other months include later ones, so this is a
held-out check, not a forecast. Every feature is known when the item arrives.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

SCORED = ["W_Validate application", "W_Call incomplete files"]
FEATS = ["goal", "app_type", "amount", "credit_score", "first_offer_amount", "n_offers",  # offers made before the item
         "prior_inc", "prior_val", "age_d", "hour", "dow"]


def label(g: pd.DataFrame) -> pd.Series:
    t = g.type.values
    out = []
    for i in range(len(t)):
        later = t[i + 1:]
        bad = -1
        if t[i] == "W_Validate application":
            bad = 0
            for x in later:
                if x == "W_Call incomplete files":
                    bad = 1
                    break
                if x == "W_Validate application":
                    break
        elif t[i] == "W_Call incomplete files":
            bad, seen = 0, False
            for x in later:
                if x == "W_Validate application":
                    seen = True
                elif x == "W_Call incomplete files" and seen:
                    bad = 1
                    break
        out.append(bad)
    return pd.Series(out, index=g.index)


def main(d: str):
    d = Path(d)
    w = pd.read_csv(d / "workitems.csv")
    c = pd.read_csv(d / "cases.csv").set_index("case")
    w = w.sort_values(["case", "ready", "seq"]).reset_index(drop=True)
    w["bad"] = w.groupby("case", group_keys=False)[["type"]].apply(label)
    g = w.groupby("case").type
    w["prior_inc"] = g.transform(lambda s: (s == "W_Call incomplete files").cumsum().shift(fill_value=0))
    w["prior_val"] = g.transform(lambda s: (s == "W_Validate application").cumsum().shift(fill_value=0))
    w = w.join(c[["created", "goal", "app_type", "amount"]], on="case")
    # offer facts as they stood when the item arrived (never offers made later)
    o = pd.read_csv(d / "offers.csv").sort_values(["case", "time"])
    first = o.groupby("case").first()
    w = w.join(first[["time", "credit_score", "offered_amount"]].rename(columns={"time": "first_offer_time", "offered_amount": "first_offer_amount"}), on="case")
    known = w.first_offer_time <= w.ready
    w.loc[~known, ["credit_score", "first_offer_amount"]] = np.nan
    ot = o.groupby("case").time.apply(np.array)
    w["n_offers"] = [int((ot.get(cid, np.array([])) <= r).sum()) for cid, r in zip(w.case, w.ready)]
    w["age_d"] = (w.ready - w.created) / 1440
    w["hour"] = ((w.ready / 60) % 24).astype(int)
    w["dow"] = ((w.ready / 1440).astype(int) + 4) % 7  # 2016-01-01 was a Friday
    w["month"] = (w.created / 1440 / 30.44).astype(int)
    for col in ["goal", "app_type"]:
        w[col] = w[col].astype("category").cat.codes
    w["score"] = np.nan
    report = {}
    for s in SCORED:
        x = w[w.type == s]
        for m in sorted(x.month.unique()):
            tr, te = x[x.month != m], x[x.month == m]
            clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05,
                                                 categorical_features=[0, 1], random_state=0)
            clf.fit(tr[FEATS], tr.bad)
            w.loc[te.index, "score"] = clf.predict_proba(te[FEATS])[:, 1]
        x = w[w.type == s]
        rows = []
        for share in [0.1, 0.2, 0.3, 0.4, 0.5]:
            cl = x[x.score <= x.score.quantile(share)]
            rows.append({"clear_share": share, "cleared": int(len(cl)), "wrong": int(cl.bad.sum()),
                         "wrong_rate": round(float(cl.bad.mean()), 4)})
        report[s] = {"items": int(len(x)), "base_rate": round(float(x.bad.mean()), 4),
                     "auc": round(float(roc_auc_score(x.bad, x.score)), 4), "clear_curve": rows}
        print(s, report[s]["auc"], report[s]["base_rate"], rows[0])
    # percentile of each scored item within its step (0 = safest)
    w["pct"] = np.nan
    for s in SCORED:
        m = w.type == s
        w.loc[m, "pct"] = w.loc[m, "score"].rank(pct=True, method="first")
    w[["case", "seq", "type", "ready", "touch_min", "resources", "bad", "score", "pct"]].to_csv(d / "scored.csv", index=False)
    Path("results").mkdir(exist_ok=True)
    Path("results/model.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
