#!/usr/bin/env python3
"""E1 observer: records what happens while a person runs the experiment by hand (standard library only).

It changes nothing in the platform. The person starts the simulator, kills the engine, starts it and runs verify.
Run it from the root of the repository, in its own terminal, BEFORE the simulator:

    python evidence/E1/e1_observe.py            (Windows: py evidence/E1/e1_observe.py)

Writes E1_timeline.txt, E1_snapshot.txt, E1_engine.log, E1_leaderboard.txt and E1_webhook.txt to evidence/ (--out).
"""
import argparse
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE, SPEEDUP, START_DELAY_S = "nazare-scoring-engine", 4, 10
KILL_AT = 305                                   # event seconds
KAFKA = ["docker", "compose", "exec", "-T", "kafka"]
BOOT = ["--bootstrap-server", "kafka:9092"]

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(ROOT / "evidence"))
OUT = Path(ap.parse_args().out)
OUT.mkdir(parents=True, exist_ok=True)


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")


def write(name, text, mode="w"):
    with open(OUT / name, mode, encoding="utf-8", newline="\n") as f:
        f.write(text)


def log(msg):
    line = f"{datetime.now(timezone.utc):%H:%M:%S}  {msg}"
    print(line, flush=True)
    write("E1_timeline.txt", line + "\n", "a")


def say(msg):                                   # instructions for the person: on screen only
    print(f"\n   >>> {msg}\n", flush=True)


def groups():
    """Rows (group, topic, partition, committed, end, lag) of every consumer group."""
    rows = []
    for ln in run(KAFKA + ["kafka-consumer-groups.sh", *BOOT, "--describe", "--all-groups"]).stdout.splitlines():
        f = ln.split()
        if len(f) >= 6 and f[2].isdigit() and f[4].isdigit():
            committed = int(f[3]) if f[3].isdigit() else 0          # "-" = nothing committed yet
            rows.append((f[0], f[1], int(f[2]), committed, int(f[4]), int(f[4]) - committed))
    return rows


def lags(rows):
    s = {}
    for g, *_, lag in rows:
        g = g.replace("nazare-ingest-", "ingest-")
        s[g] = s.get(g, 0) + lag
    return s


def sample(label=""):
    s = lags(groups())
    log(f"lag: {' '.join(f'{g}={n}' for g, n in sorted(s.items()))}{label}")
    return s


def topic(name):
    """Every JSON value of a topic, from the beginning to its current end."""
    out = run(KAFKA + ["kafka-console-consumer.sh", *BOOT, "--topic", name, "--from-beginning",
                       "--timeout-ms", "4000"]).stdout
    return [json.loads(x) for x in out.splitlines() if x.startswith("{")]


def ends(name):
    out = run(KAFKA + ["kafka-get-offsets.sh", *BOOT, "--topic", name]).stdout
    return sum(int(x.rsplit(":", 1)[1]) for x in out.split() if x.count(":") == 2)


def state(field):
    return run(["docker", "inspect", "-f", "{{.State." + field + "}}", ENGINE]).stdout.strip()


def when(iso):                                  # docker time (nanoseconds) -> epoch seconds
    return datetime.fromisoformat(re.sub(r"\.(\d{6})\d*", r".\1", iso).replace("Z", "+00:00")).timestamp()


def influx(sql):
    token = re.search(r"^INFLUX3_TOKEN=(\S+)", (ROOT / "token.env").read_text(), re.M).group(1)   # never printed
    url = "http://localhost:8181/api/v3/query_sql?" + urllib.parse.urlencode({"db": "nazare", "format": "json", "q": sql})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def engine_log():
    return run(["docker", "logs", "--timestamps", ENGINE])


def simulator():
    return run(["docker", "ps", "-q", "--filter", "ancestor=nazare-simulator:1.0"]).stdout.split()


def snapshot(label):
    with ThreadPoolExecutor() as ex:
        g, w = ex.submit(groups), ex.submit(topic, "nazare.metrics.window")
        e = {t: ex.submit(ends, t) for t in ("nazare.metrics.window", "nazare.telemetry.late", "nazare.leaderboard")}
        rows, wins, e = g.result(), w.result(), {t: f.result() for t, f in e.items()}
    text = [f"== {label} ({datetime.now(timezone.utc):%H:%M:%S})",
            "group scoring-engine (topic partition committed end lag):"]
    text += [f"  {t} {p} {c} {n} {lag}" for gr, t, p, c, n, lag in sorted(rows) if gr == "scoring-engine"]
    tel = [r for r in rows if r[0] == "scoring-engine" and r[1] == "nazare.athlete.telemetry"]
    text.append(f"telemetry: committed={sum(r[3] for r in tel)} end={sum(r[4] for r in tel)} lag={sum(r[5] for r in tel)}")
    text.append(f"messages published: windows={e['nazare.metrics.window']} late={e['nazare.telemetry.late']} "
                f"leaderboard={e['nazare.leaderboard']}")
    keys = {(v["athlete_id"], v["window_start"]): v["count"] for v in wins}
    starts = sorted({ws for _, ws in keys})
    text.append(f"windows on the topic: {len(wins)} messages, {len(keys)} keys, sum of counts={sum(keys.values())}, "
                f"{len(starts)} window starts, empty={[a for (a, _), c in sorted(keys.items()) if c == 0]}")
    write("E1_snapshot.txt", "\n".join(text) + "\n\n", "a")
    for t in text:
        log("  " + t)
    return {"sum": sum(keys.values()), "windows": len(keys), "committed": sum(r[3] for r in tel)}


# ---------------------------------------------------------------------------------------------------------------
for name in ("E1_timeline.txt", "E1_snapshot.txt"):
    write(name, "")
log("# E1 timeline (UTC) - seed 12, 10 min, speedup 4; the engine is killed and started by hand")
if state("Status") != "running":
    raise SystemExit("scoring-engine is not running: start the platform first")
say("Observador pronto. Arranca o simulador no outro terminal.")
while not simulator():
    time.sleep(0.5)
sim = simulator()[0]
while "will send" not in (out := run(["docker", "logs", sim]).stdout):
    time.sleep(0.3)
heat0 = time.time() + START_DELAY_S             # the simulator waits 10 s, then event second 0 is published


def event(t=None):
    return ((t or time.time()) - heat0) * SPEEDUP


log("simulator: " + out.splitlines()[0])
while event() < KILL_AT - 60:
    sample(f"   (event {event():.0f} s)")
    time.sleep(4)
say("Escreve no terminal 2, SEM carregar em Enter:   docker compose kill scoring-engine")
while event() < KILL_AT - 12:
    time.sleep(0.2)
for n in (3, 2, 1):
    print(f"   {n} ...", flush=True)
    time.sleep(1)
say("ENTER agora!")
while state("Status") == "running":
    time.sleep(0.2)
killed = when(state("FinishedAt"))
log(f"scoring-engine: {state('Status')} (exit code {state('ExitCode')}) at event {event(killed):.0f} s")
say("Motor morto. Espera pela fotografia, NÃO o arranques ainda.")
dead = snapshot("engine dead")
say("Fotografia tirada. Agora:   docker compose start scoring-engine")
while state("Status") != "running":
    time.sleep(0.2)
started = when(state("StartedAt"))
log(f"scoring-engine: started at event {event(started):.0f} s, after {started - killed:.0f} s dead")

zero = 0
while zero < 2:
    s = sample(f"   (event {event():.0f} s)")
    zero = zero + 1 if not simulator() and not any(n for g, n in s.items() if g != "ingest-platform") else 0
    if time.time() - started > 600:
        log("timeout: the lag did not go back to 0")
        break
    time.sleep(4)
log("simulator finished and every lag is 0; waiting 60 s for the last windows, writes and engine stats")
time.sleep(60)

end = snapshot("end")
elog = [x for x in (engine_log().stdout + engine_log().stderr).splitlines()
        if re.search(r"scoring-engine (restored|started|stats|stopping)|Traceback|Z [\w.]*(Error|Exception)\b", x)]
write("E1_engine.log", "\n".join(sorted(elog)) + "\n")
after = [x for x in sorted(elog) if when(x.split()[0]) >= started]
restored = next((x for x in after if "restored" in x), "no 'restored' line")
stats = json.loads(re.search(r"stats (\{.*?\})", [x for x in after if "stats" in x][-1]).group(1).replace("'", '"'))
log("engine after the restart: " + restored.split("scoring-engine ", 1)[-1])
log(f"engine after the restart: {stats}")
log(f"H2: read again from committed offset {dead['committed']}: ok + late + dup = "
    f"{stats['ok'] + stats['late'] + stats['dup']}, end - committed = {end['committed'] - dead['committed']}")
log(f"H3: windows published before the kill {dead['sum']} + ok after the restart {stats['ok']} = "
    f"{dead['sum'] + stats['ok']}; windows at the end = {end['sum']}")

one = {k: influx(f"SELECT {sql} AS n FROM {t}")[0]["n"] for k, sql, t in (
    ("telemetry_rows", "COUNT(*)", "athlete_telemetry"), ("window_rows", "COUNT(*)", "athlete_window"),
    ("window_sum", 'SUM("count")', "athlete_window"), ("late_rows", "COUNT(*)", "late_event"),
    ("leaderboard_rows", "COUNT(*)", "leaderboard"))}
log("influx: " + " ".join(f"{k}={v}" for k, v in one.items()))
rows = influx("SELECT time, athlete_id, pos, total_x10 FROM leaderboard ORDER BY time")
write("E1_leaderboard.txt", "# every row of the leaderboard table in order of arrival (time = arrival, UTC)\n"
      f"# engine killed {datetime.fromtimestamp(killed, timezone.utc):%H:%M:%S.%f}, "
      f"started {datetime.fromtimestamp(started, timezone.utc):%H:%M:%S.%f}\n"
      + "".join(f"{r['time']}  {r['athlete_id']}  pos={r['pos']}  total_x10={r['total_x10']}\n" for r in rows))
hook = [x for x in run(["docker", "compose", "logs", "--timestamps", "--no-log-prefix", "webhook"]).stdout.splitlines()
        if '"message"' in x]
write("E1_webhook.txt", "\n".join(hook) + "\n")
log(f"webhook: {len(hook)} alerts, {sum('signal_lost' in x for x in hook)} signal_lost")
say("Observador terminado. Último passo, o verify:\n"
    "       docker compose --profile tools run --rm verify --seed 12 --heat-minutes 10")
