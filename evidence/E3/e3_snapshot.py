#!/usr/bin/env python3
"""E3 snapshot: the state of the platform at one moment, so that 'before' and 'after' can be compared
(standard library only). It changes nothing. Run it from the root of the repository:

    python evidence/E3/e3_snapshot.py E3 antes      (Windows: py evidence/E3/e3_snapshot.py E3 antes)

Appends to evidence/<experiment>_snapshot.txt and compares with the first snapshot of that file.
"""
import argparse
import hashlib
import json
import re
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KAFKA = ["docker", "compose", "exec", "-T", "kafka"]
BOOT = ["--bootstrap-server", "kafka:9092"]
DERIVED = {"windows": "nazare.metrics.window", "late": "nazare.telemetry.late", "leaderboard": "nazare.leaderboard"}

ap = argparse.ArgumentParser()
ap.add_argument("experiment", help="E3 or E3b")
ap.add_argument("label", help="antes, parado, depois ...")
ap.add_argument("--out", default=str(ROOT / "evidence"))
args = ap.parse_args()
FILE = Path(args.out) / f"{args.experiment}_snapshot.txt"


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def group():
    """(topic, partition, committed, end, lag) of the engine's consumer group."""
    out = run(KAFKA + ["kafka-consumer-groups.sh", *BOOT, "--describe", "--group", "scoring-engine"]).stdout
    rows = [ln.split()[1:6] for ln in out.splitlines() if ln.startswith("scoring-engine")]
    return sorted((t, int(p), int(c) if c.isdigit() else 0, int(e), int(lag) if lag.isdigit() else int(e))
                  for t, p, c, e, lag in rows)


def published(topic):
    """Messages ever sent to a topic (its end offsets): the compaction does not change this number."""
    out = run(KAFKA + ["kafka-get-offsets.sh", *BOOT, "--topic", topic]).stdout
    return sum(int(x.rsplit(":", 1)[1]) for x in out.split() if x.count(":") == 2)


def latest(topic):
    """Last value of each key, as a reader of the compacted topic sees it."""
    out = run(KAFKA + ["kafka-console-consumer.sh", *BOOT, "--topic", topic, "--from-beginning", "--timeout-ms", "4000",
                       "--property", "print.key=true"]).stdout
    return {k: json.loads(v) for k, _, v in (ln.partition("\t") for ln in out.splitlines()) if v.startswith("{")}


def influx(sql):
    token = re.search(r"^INFLUX3_TOKEN=(\S+)", (ROOT / "token.env").read_text(), re.M).group(1)   # never printed
    url = "http://localhost:8181/api/v3/query_sql?" + urllib.parse.urlencode({"db": "nazare", "format": "json", "q": sql})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    return json.load(urllib.request.urlopen(req, timeout=30))


now = datetime.now(timezone.utc)
with ThreadPoolExecutor() as ex:                # the JVM tools take seconds each: run them side by side
    g = ex.submit(group)
    sent = {n: ex.submit(published, t) for n, t in DERIVED.items()}
    last = {n: ex.submit(latest, t) for n, t in DERIVED.items()}
    g, sent, last = g.result(), {n: f.result() for n, f in sent.items()}, {n: f.result() for n, f in last.items()}

text = [f"== {args.label} ({now:%Y-%m-%d %H:%M:%S} UTC)", "group scoring-engine (topic partition committed end lag):"]
text += ["  " + " ".join(map(str, r)) for r in g]
tel = [r for r in g if r[0] == "nazare.athlete.telemetry"]
text.append(f"telemetry: committed={sum(r[2] for r in tel)} end={sum(r[3] for r in tel)} lag={sum(r[4] for r in tel)}")
same = {}                                       # what must not change between 'before' and 'after'
for n in DERIVED:
    same[f"kafka {n}"] = f"keys={len(last[n])} sha256={digest(last[n])}"
    text.append(f"kafka {n}: published={sent[n]} {same[f'kafka {n}']}")
text.append(f"windows: sum of counts={sum(v['count'] for v in last['windows'].values())}")

for table in ("athlete_telemetry", "athlete_window", "late_event"):
    rows = influx(f"SELECT * FROM {table} ORDER BY time, athlete_id")
    same[f"influx {table}"] = f"rows={len(rows)} sha256={digest(rows)}"
    text.append(f"influx {table}: {same[f'influx {table}']}")
board = influx("SELECT athlete_id, pos, total_x10 FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY athlete_id "
               "ORDER BY time DESC) AS n FROM leaderboard) WHERE n = 1 ORDER BY pos")
same["influx leaderboard (latest row per athlete)"] = digest(board)
text.append(f"influx leaderboard: rows={influx('SELECT COUNT(*) AS n FROM leaderboard')[0]['n']}; latest per athlete: "
            + " ".join(f"{r['pos']}:{r['athlete_id']}={r['total_x10']}" for r in board) + f" sha256={digest(board)}")

hook = [x for x in run(["docker", "compose", "logs", "--no-log-prefix", "webhook"]).stdout.splitlines() if '"message"' in x]
text.append("alerts: total=%d %s" % (len(hook), " ".join(
    f"{a}={sum(a in x for x in hook)}" for a in ("hr_critical", "signal_lost", "hs_advisory"))))
status = run(["docker", "inspect", "-f", "{{.State.Status}}, started {{.State.StartedAt}}", "nazare-scoring-engine"]).stdout
text.append("engine: container " + status.strip())
p = run(["docker", "logs", "nazare-scoring-engine"])
elog = [x for x in (p.stdout + p.stderr).splitlines() if re.search(r"scoring-engine (restored|started|stats|stopping)", x)]
for word in ("restored", "stats"):
    text.append("engine: " + next((x for x in reversed(elog) if word in x), f"no '{word}' line"))

first = re.search(r"^same: (\{.*\})$", FILE.read_text(encoding="utf-8"), re.M) if FILE.exists() else None
if first:
    ref = json.loads(first.group(1))
    text.append("compared with the first snapshot:")
    text += [f"  {'EQUAL    ' if ref[k] == v else 'DIFFERENT'} {k}" for k, v in same.items()]
text.append("same: " + json.dumps(same))
with open(FILE, "a", encoding="utf-8", newline="\n") as f:
    f.write(("\n" if first else "") + "\n".join(text) + "\n")
print("\n".join(text[:-1]))
