import gzip
import subprocess
import sys
import csv
from pathlib import Path

XES = """<?xml version="1.0"?><log xmlns="http://www.xes-standard.org/"><trace>
<string key="concept:name" value="A1"/><string key="LoanGoal" value="Car"/><string key="ApplicationType" value="New credit"/><float key="RequestedAmount" value="5000"/>
<event><string key="concept:name" value="A_Create Application"/><date key="time:timestamp" value="2016-01-04T09:00:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Validate application"/><string key="lifecycle:transition" value="start"/><string key="org:resource" value="User_1"/><date key="time:timestamp" value="2016-01-04T10:00:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Validate application"/><string key="lifecycle:transition" value="suspend"/><string key="org:resource" value="User_1"/><date key="time:timestamp" value="2016-01-04T10:10:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Validate application"/><string key="lifecycle:transition" value="resume"/><string key="org:resource" value="User_2"/><date key="time:timestamp" value="2016-01-05T10:00:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Validate application"/><string key="lifecycle:transition" value="ate_abort"/><string key="org:resource" value="User_2"/><date key="time:timestamp" value="2016-01-05T13:00:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Call incomplete files"/><string key="lifecycle:transition" value="start"/><string key="org:resource" value="User_2"/><date key="time:timestamp" value="2016-01-05T13:00:00.000+01:00"/></event>
<event><string key="concept:name" value="W_Call incomplete files"/><string key="lifecycle:transition" value="complete"/><string key="org:resource" value="User_2"/><date key="time:timestamp" value="2016-01-05T13:05:00.000+01:00"/></event>
<event><string key="concept:name" value="A_Pending"/><date key="time:timestamp" value="2016-01-06T09:00:00.000+01:00"/></event>
</trace></log>"""


def test_prep_measures_touch_time(tmp_path: Path):
    src = tmp_path / "t.xes.gz"
    with gzip.open(src, "wt") as f:
        f.write(XES)
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "scripts/prep.py"), str(src), str(tmp_path)], check=True)
    rows = list(csv.DictReader(open(tmp_path / "workitems.csv")))
    v = [r for r in rows if r["type"] == "W_Validate application"][0]
    assert float(v["touch_min"]) == 70.0  # 10 min, then a 3 h stretch capped at 60
    assert v["capped"] == "1" and v["n_res"] == "2" and v["outcome"] == "abort"
    c = list(csv.DictReader(open(tmp_path / "cases.csv")))[0]
    assert c["result"] == "funded" and c["incomplete_calls"] == "1"
