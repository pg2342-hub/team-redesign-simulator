# Team Redesign Simulator

**Demo page:** https://pranavgudise.dev/team-redesign-simulator/

Pick which steps of a real loan desk's work an AI agent takes on, then replay 47 weeks of that team's real work under two ways of handing it over: the agent drafts and a person approves every case, or the agent finishes the lowest-risk cases alone and drafts the rest.

The data is the BPI Challenge 2017 log (4TU.ResearchData, CC BY 4.0): 31,509 loan applications a Dutch bank handled in 2016, 149,104 logged pieces of work, 148 anonymous staff IDs. Here the log stands in for a map of how the team works; a real engagement would start from what the team actually does across its apps.

## What it found

- 48% of applications needed at least one call for missing documents. Funded loans with that loop took a median 16.7 days, against 11.1 without it.
- Handing document checks and missing-document calls to an agent that drafts, with a person approving every case, would free 107 of 374 weekly logged working hours (29%) if approval took half of today's time (an assumption the page lets you change). The busiest week falls from 506 to 349 hours, under today's usual week of 367.
- Letting the agent finish the safest fifth of that work alone adds only 12 more hours a week, and about 53 incomplete files plus 19 missing-document requests that needed a repeat would go through each week. From the fields in this log, a model can rank document checks by risk (AUC 0.67) but cannot find safe ones: even the safest tenth came back incomplete 35% of the time, against 59% overall.
- The two numbers that decide the business case, real approval time and whether an agent reading the documents can tell a complete file, are what a first pilot has to measure.

## How it works

1. `scripts/prep.py` turns the XES log into work items and offers. Logged working time is each stretch from a start or resume to the next suspend, complete or abort, capped at 60 minutes because the log leaves some items open overnight.
2. `scripts/model.py` labels rework (a document check followed by a call for missing documents; a missing-document call followed by another one) and scores each item from fields known when it arrives (offers count only if made before the item), cross-fitted by month. Other months include later ones, so this is a held-out check, not a forecast.
3. `scripts/export.py` packs weekly hours and risk-ranked buckets into `docs/data.json` (56 KB).
4. `sim/engine.js` replays every week under a redesign. The page and `scripts/report.js` run the same engine.

## Run it yourself

```
pip install pandas scikit-learn
python3 scripts/prep.py "BPI Challenge 2017.xes.gz" data/
python3 scripts/model.py data/
python3 scripts/export.py data/ docs/data.json
node scripts/report.js docs/data.json results/summary.json
node --test tests/*.test.js && python3 -m pytest -q tests/
```

The raw log is not in this repo; download it from 4TU.ResearchData (doi 10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b).
