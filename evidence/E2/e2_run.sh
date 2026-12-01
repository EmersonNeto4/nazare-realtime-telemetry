#!/bin/bash
# E2 timeline: simulator (seed 12) -> stop influxdb3-core at +60 s -> start at +120 s -> lag back to 0 -> verify.
# Writes the timeline to $OUT/E2_timeline.txt and the verify output to $OUT/E2_verify_seed12.txt.
#
# The script that produced evidence/E2_timeline.txt (2026-11-30). Only the "cd" line changed: it used to name the
# folder of the run, now it goes to the root of the repository from wherever the script is.
# Before running it: a clean platform (docker compose down -v, token, docker compose up -d --build).
#   bash evidence/E2/e2_run.sh <output folder>
cd "$(dirname "$0")/../.." || exit 1
OUT="$1"; mkdir -p "$OUT"
T="$OUT/E2_timeline.txt"; : > "$T"
ts()  { date -u +%H:%M:%S; }
log() { echo "$(ts)  $*" | tee -a "$T"; }
lag() {   # summed LAG per consumer group (committed offset vs log end)
  docker compose exec -T kafka kafka-consumer-groups.sh --bootstrap-server kafka:9092 --describe --all-groups 2>/dev/null |
    awk '$1!="GROUP" && NF>=6 && $6 ~ /^[0-9]+$/ {s[$1]+=$6} END {for (g in s) printf "%s=%d\n", g, s[g]}' |
    sed 's/^nazare-ingest-/ingest-/' | sort | tr '\n' ' '
}
sample() { log "lag: $(lag)"; }

log "# E2 timeline - seed 12, 10 min, speedup 4; clean platform (down -v, new token, up -d --build)"
log "\$ docker compose --profile run run --rm simulator --seed 12 --heat-minutes 10 --speedup 4   (terminal 1)"
docker compose --profile run run --rm simulator --seed 12 --heat-minutes 10 --speedup 4 > "$OUT/sim.log" 2>&1 &
SIM=$!
T0=$(date +%s)
el() { echo $(( $(date +%s) - T0 )); }

while [ "$(el)" -lt 60 ]; do sample; sleep 8; done
log "t=+$(el)s  \$ docker compose stop influxdb3-core"
docker compose stop influxdb3-core >/dev/null 2>&1
log "t=+$(el)s  influxdb3-core: $(docker inspect -f '{{.State.Status}}' nazare-influxdb3)"
while [ "$(el)" -lt 120 ]; do sample; sleep 8; done
log "t=+$(el)s  \$ docker compose start influxdb3-core"
docker compose start influxdb3-core >/dev/null 2>&1
until [ "$(docker inspect -f '{{.State.Health.Status}}' nazare-influxdb3)" = "healthy" ]; do sleep 1; done
log "t=+$(el)s  influxdb3-core healthy"

zero=0
while :; do
  L="$(lag)"; log "lag: $L"
  sim_done=0; kill -0 $SIM 2>/dev/null || sim_done=1
  ingest_nonzero=$(echo "$L" | tr ' ' '\n' | grep '^ingest-' | grep -v '=0$' | wc -l | tr -d ' ')
  if [ "$sim_done" = 1 ] && [ "$ingest_nonzero" = 0 ]; then zero=$((zero+1)); else zero=0; fi
  [ "$zero" -ge 2 ] && break
  [ "$(el)" -gt 600 ] && { log "timeout"; break; }
  sleep 8
done
wait $SIM
log "t=+$(el)s  simulator: $(grep -E 'done:' "$OUT/sim.log")"
log "t=+$(el)s  all ingest groups at lag 0; waiting 60 s for the last windows before verify"
sleep 60
log "t=+$(el)s  \$ docker compose --profile tools run --rm verify --seed 12 --heat-minutes 10"
docker compose --profile tools run --rm verify --seed 12 --heat-minutes 10 2>&1 | grep -E '^\[(PASS|FAIL|warn)' > "$OUT/E2_verify_seed12.txt"
cat "$OUT/E2_verify_seed12.txt" | tee -a "$T"
log "end"
