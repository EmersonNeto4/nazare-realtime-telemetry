# Nazaré big-wave telemetry: a real-time scoring platform

A real-time data platform for a big-wave surf heat at Nazaré. A simulator publishes athlete telemetry,
buoy readings and judges' scores to **Kafka**. A **stream-processing scoring engine** turns them into
30-second event-time windows, flags late and duplicate readings, and keeps a live leaderboard.
**Telegraf** moves everything into **InfluxDB 3**, which fires **alarms** to a webhook, and **Grafana**
shows the heat live. The whole stack comes up with one command, in three isolated network zones.

Group project for **Cloud Information Systems (SIC)**, BSc in Artificial Intelligence and Data Science
(LIACD), University of Coimbra, 2026/27.

## Authors

- **Emerson Neto** ([@EmersonNeto4](https://github.com/EmersonNeto4)): the scoring engine
- **Gonçalo Bento** ([@bentoagoncalo-lgtm](https://github.com/bentoagoncalo-lgtm)): the platform

### What I did

I owned the **scoring engine** (`scoring_engine/core.py` and `scoring_engine/engine.py`):

- **Event-time windows:** 30 s tumbling windows per athlete, with integer arithmetic, empty windows for
  athletes without data (which drive the `signal_lost` alarm) and verdicts `ok` / `late` / `dup` for
  every reading. Late readings go to a side-output topic.
- **Watermark** taken as the minimum across Kafka partitions, with idle-partition handling, so that a
  partition that runs ahead cannot close windows that others still need.
- **Leaderboard** merged by the maximum of `(rev, score_x10, valid)`: commutative, associative and
  idempotent, so the result does not depend on ordering, batching, duplicates or replays.
- **Crash recovery and replay:** at start-up the engine restores the closed windows from its own output
  topic, so a killed engine or a consumer-group reset produces the same results as a clean run.
- Design decisions D3, D4, D5, D6 and D12 of the report, Checkpoint B (public tests plus extra tests
  in `scoring_engine/tests/*_extra.py`, checked against the simulator's oracle on other seeds) and
  experiments **E1** (engine killed mid-heat) and **E3** (telemetry re-read from the start), each with
  the hypothesis written before the run (`evidence/E1.md`, `evidence/E3.md`).

Gonçalo built the platform: the network zones and services in `compose.yaml`, the Telegraf pipelines,
the idempotent setup jobs and alarms, and the Grafana dashboard. Integration, validation, the README
and the report were joint work.

## Architecture

```text
┌─ field (internal, no egress) ─────────────────────────────────┐
│ simulator ── telemetry, buoy, scores, control ──▶ kafka:9092  │
└───────────────────────────────────────────────────────────────┘
                               │
┌─ stream ──────────────────────────────────────────────────────┐
│ kafka (8 topics) ◀┈┈ kafka-init (job)                         │
│   ├── telemetry, buoy, scores, control ──▶ scoring-engine     │
│   ◀── windows, late, leaderboard ───────── scoring-engine     │
│   ◀── platform.metrics ─────────────────── telegraf-edge      │
│   └── 7 topics ──▶ telegraf-ingest                            │
└───────────────────────────────────────────────────────────────┘
                               │
┌─ storage ─────────────────────────────────────────────────────┐
│ influxdb3-core ◀┈┈ influxdb3-init, alarms-init (jobs)         │
│   ├── triggers ──▶ notifier ──▶ webhook (alerts)              │
│   ├── SQL ──▶ grafana :3000 (provisioned dashboard)           │
│   └── SQL ──▶ explorer :8888                                  │
└───────────────────────────────────────────────────────────────┘
```

## Stack

Docker Compose · Apache Kafka 4.0 · Python 3 (scoring engine, `kafka-python`) · Telegraf 1.40 ·
InfluxDB 3 Core (SQL, Processing Engine triggers) · Grafana 12 · LaTeX for the report.

## How to run

Requirements: Docker Desktop (or Docker Engine with Compose v2) with about 8 GB of memory, free ports
9094, 8181, 8888 and 3000 on `127.0.0.1`, and internet access on the first start. No local Python,
Kafka or InfluxDB is needed. Run from the repository root (PowerShell on Windows).

```bash
# 1. Create the admin token (writes token.env and secrets/, both git-ignored)
docker run --rm -v "$PWD:/work" -w /work python:3.12-slim python scripts/make_token.py   # PowerShell: "${PWD}:/work"

# 2. Start everything: topics, database, tables, alarm triggers and dashboard
docker compose up -d --build
docker compose ps -a

# 3. Run a heat (10 minutes of event time, sent 4x faster)
docker compose --profile run run --rm simulator --seed 2026 --heat-minutes 10 --speedup 4

# 4. Check the results, with the same seed and duration, 1–2 minutes after the heat ends
docker compose --profile tools run --rm verify --seed 2026 --heat-minutes 10

# Start over (deletes all data)
docker compose down -v
```

Dashboard: <http://localhost:3000> · InfluxDB Explorer: <http://localhost:8888> · alarms:
`docker compose logs webhook`.

Engine tests, without Docker: `cd scoring_engine && python -m unittest discover -s tests -v`.

The full run guide, with expected outputs, troubleshooting and known limitations, is in
[docs/README.pt.md](docs/README.pt.md) (Portuguese). Design decisions are in
[DECISIONS.md](DECISIONS.md) and the report in `report/relatorio.tex`.

## Credits: code provided by the teaching staff

The project started from a starter kit provided by the SIC teaching staff. It is the first commit of
this repository (`chore: código inicial do enunciado (tal como fornecido)`), so `git diff` against
it shows exactly what we changed. The following were **provided by the teaching staff** and were
not modified, as the brief required:

- `simulator/`: the heat simulator and its reference oracle
- `scripts/verify/` and `scripts/probe/`: the validation job and the network-zone probe
- `scripts/make_token.py`: the InfluxDB token generator
- `scoring_engine/main.py`: the engine's entry point (`core.py` and `engine.py` are ours)
- `webhook/`: the alert receiver
- `grafana/provisioning/` and `explorer/config/`: data source and provider configuration
- `scoring_engine/tests/test_public.py`, `harness.py` and `check_other_seeds.py`: the public tests

`compose.yaml`, `telegraf/*.conf`, `scripts/setup/setup.sh` and the dashboard were provided as
skeletons with TODOs and completed by us. The project brief, validation guide and lab materials are
not included.
