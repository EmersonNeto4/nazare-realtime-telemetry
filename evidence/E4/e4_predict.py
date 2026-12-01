#!/usr/bin/env python3
"""E4 prediction: which alerts should the threshold triggers send when the same heat is written twice?

Input: the heat as JSON lines, from the simulator itself (no Kafka needed), run from the root of the repository:

  docker run --rm -v "$PWD/simulator:/sim:ro" -v "$PWD/out:/out" python:3.12-slim \
      python /sim/simulator.py --mode jsonl --seed 12 --heat-minutes 10 --t0 0 --out /out/heat.jsonl
  docker run --rm -v "$PWD:/w:ro" -v "$PWD/out:/out:ro" python:3.12-slim python -I /w/evidence/E4/e4_predict.py /out/heat.jsonl

Model of the threshold_deadman_checks plugin (decision 12 of DECISIONS.md, D11): one counter per row identifier
(measurement:field:level:<every tag>); a breach adds 1, a value that does not breach sets it to 0, and when it
reaches trigger_count the alert is sent and the counter goes back to 0. The counter lives in the server's memory, so
copy 2 starts from the counters that copy 1 left. Rows are taken in delivery order (Kafka keeps the order of one
key, and Telegraf writes in the order it reads).
"""
import json
import sys


def run(rows, counters, condition, trigger_count, key, value):
    counters = dict(counters)
    alerts = []
    for r in rows:
        v = r["value"]
        k = key(v)
        if condition(value(v)):
            counters[k] = counters.get(k, 0) + 1
            if counters[k] >= trigger_count:
                alerts.append((k, value(v), v["ts"] / 1000))
                counters[k] = 0
        else:
            counters[k] = 0
    return counters, alerts


def show(name, alerts):
    for k, actual, ts in alerts:
        print(f"  {name:12} {k}  ultima {actual}  (ts {ts:.1f} s de evento)")
    if not alerts:
        print(f"  {name:12} (nenhum)")


rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
rows.sort(key=lambda r: r["deliver_ms"])
tel = [r for r in rows if r["topic"] == "nazare.athlete.telemetry"]
buoy = [r for r in rows if r["topic"] == "nazare.buoy.conditions"]

hr = dict(condition=lambda x: x > 185, trigger_count=10, key=lambda v: (v["athlete_id"], v["phase"]), value=lambda v: v["hr_bpm"])
hs = dict(condition=lambda x: x > 8, trigger_count=3, key=lambda v: v["buoy_id"], value=lambda v: v["hs_m"])

c_hr1, a_hr1 = run(tel, {}, **hr)
c_hs1, a_hs1 = run(buoy, {}, **hs)
c_hr2, a_hr2 = run(tel, c_hr1, **hr)
c_hs2, a_hs2 = run(buoy, c_hs1, **hs)

print("copy 1:")
show("hr_critical", a_hr1)
show("hs_advisory", a_hs1)
print("counters left by copy 1 (not zero):", {str(k): v for k, v in {**c_hr1, **c_hs1}.items() if v} or "none")
print("copy 2 (same rows, written again):")
show("hr_critical", a_hr2)
show("hs_advisory", a_hs2)
print("signal_lost watches athlete_window, which only gets rows the engine publishes: see the hypothesis (H4).")
