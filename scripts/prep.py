"""Turn the BPI Challenge 2017 event log into work items the simulator can replay.

    python scripts/prep.py "data/BPI Challenge 2017.xes.gz" data/

Writes data/workitems.csv (one row per piece of work a person did) and data/cases.csv
(one row per loan application) and data/offers.csv (one row per offer, with its time). Touch time is the time between a start or resume and the
next suspend, complete or abort by the same work item; a single stretch is capped (see CAP_MIN)
because the log keeps some items open overnight.
"""

from __future__ import annotations

import csv
import gzip
import sys
from datetime import datetime
from pathlib import Path
from xml.etree.ElementTree import iterparse

CAP_MIN = 60.0  # longest single stretch of hands-on time we believe, in minutes
EPOCH = datetime.fromisoformat("2016-01-01T00:00:00+00:00")


def ts(v: str) -> float:
    """Minutes since 2016-01-01 UTC."""
    d = datetime.fromisoformat(v)
    return (d - EPOCH).total_seconds() / 60.0


def attrs(el) -> dict:
    out = {}
    for c in el:
        tag = c.tag.rsplit("}", 1)[-1]
        if tag in ("string", "date", "float", "int", "boolean", "id"):
            out[c.get("key")] = c.get("value")
    return out


def traces(path: str):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rb") as fh:
        for ev, el in iterparse(fh, events=("end",)):
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "trace":
                t = attrs(el)
                events = [attrs(e) for e in el if e.tag.rsplit("}", 1)[-1] == "event"]
                yield t, events
                el.clear()


def work_items(events):
    """Split each W_ activity of a case into instances and measure them."""
    open_items: dict[str, dict] = {}
    done = []
    for e in events:
        name = e.get("concept:name", "")
        if not name.startswith("W_"):
            continue
        tr = e.get("lifecycle:transition", "")
        t = ts(e["time:timestamp"])
        res = e.get("org:resource", "")
        it = open_items.get(name)
        if tr == "schedule" or (it is None and tr in ("start", "resume")):
            if it is not None:
                done.append(it)
            it = {"type": name, "ready": t, "first_start": None, "end": None, "touch": 0.0,
                  "stretches": 0, "capped": 0, "seg_start": None, "res": set(), "outcome": "open"}
            open_items[name] = it
        if it is None:
            continue
        if tr in ("start", "resume"):
            if it["seg_start"] is not None:  # a second start with no pause: count the first stretch
                d = max(0.0, t - it["seg_start"])
                if d > CAP_MIN:
                    d = CAP_MIN
                    it["capped"] += 1
                it["touch"] += d
                it["stretches"] += 1
            if it["first_start"] is None:
                it["first_start"] = t
            it["seg_start"] = t
            it["res"].add(res)
        elif tr in ("suspend", "complete", "ate_abort", "withdraw"):
            if it["seg_start"] is not None:
                d = max(0.0, t - it["seg_start"])
                if d > CAP_MIN:
                    d = CAP_MIN
                    it["capped"] += 1
                it["touch"] += d
                it["stretches"] += 1
                it["seg_start"] = None
            if tr != "suspend":
                it["end"] = t
                it["outcome"] = {"complete": "complete", "ate_abort": "abort", "withdraw": "withdraw"}[tr]
                done.append(it)
                open_items.pop(name, None)
    done.extend(open_items.values())
    return done


def main(src: str, outdir: str):
    out = Path(outdir)
    wf = open(out / "workitems.csv", "w", newline="")
    cf = open(out / "cases.csv", "w", newline="")
    of = open(out / "offers.csv", "w", newline="")
    ow = csv.writer(of)
    ow.writerow(["case", "time", "credit_score", "offered_amount"])
    ww = csv.writer(wf)
    cw = csv.writer(cf)
    ww.writerow(["case", "seq", "type", "ready", "first_start", "end", "touch_min", "stretches",
                 "capped", "n_res", "resources", "outcome"])
    cw.writerow(["case", "created", "closed", "result", "goal", "app_type", "amount", "credit_score",
                 "first_offer_amount", "n_offers", "incomplete_calls", "fraud_checks"])
    n = 0
    for t, events in traces(src):
        events.sort(key=lambda e: e["time:timestamp"])
        cid = t.get("concept:name")
        created = ts(events[0]["time:timestamp"])
        closed = ts(events[-1]["time:timestamp"])
        result = "open"
        score = offer_amt = None
        n_offers = 0
        for e in events:
            nm = e.get("concept:name", "")
            if nm in ("A_Pending", "A_Denied", "A_Cancelled") and result == "open":
                result = {"A_Pending": "funded", "A_Denied": "denied", "A_Cancelled": "cancelled"}[nm]
            if nm == "O_Create Offer":
                n_offers += 1
                ow.writerow([cid, round(ts(e["time:timestamp"]), 2), e.get("CreditScore"), e.get("OfferedAmount")])
                if score is None:
                    score = e.get("CreditScore")
                    offer_amt = e.get("OfferedAmount")
        items = work_items(events)
        items.sort(key=lambda i: i["ready"])
        inc = sum(1 for i in items if i["type"] == "W_Call incomplete files")
        fraud = sum(1 for i in items if i["type"] == "W_Assess potential fraud")
        cw.writerow([cid, round(created, 2), round(closed, 2), result, t.get("LoanGoal"),
                     t.get("ApplicationType"), t.get("RequestedAmount"), score, offer_amt, n_offers, inc, fraud])
        for k, i in enumerate(items):
            ww.writerow([cid, k, i["type"], round(i["ready"], 2),
                         "" if i["first_start"] is None else round(i["first_start"], 2),
                         "" if i["end"] is None else round(i["end"], 2), round(i["touch"], 2),
                         i["stretches"], i["capped"], len(i["res"]), "|".join(sorted(r for r in i["res"] if r)), i["outcome"]])
        n += 1
    wf.close()
    of.close()
    cf.close()
    print(f"{n} cases")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
