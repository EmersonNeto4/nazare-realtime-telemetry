#!/bin/bash
# E4: the same heat published twice. Copy 1 -> wait -> verify -> snapshot; copy 2 (same --t0) -> wait -> snapshot -> verify.
# Run from anywhere, on a clean platform (docker compose down -v, token, docker compose up -d --build):
#   bash evidence/E4/e4_run.sh <output folder>
# Writes E4_timeline.txt, E4_snapshot.txt, E4_verify_copy1.txt, E4_verify_copy2.txt, E4_webhook.txt and E4_engine.log.
cd "$(dirname "$0")/../.." || exit 1
OUT="$1"; mkdir -p "$OUT"
SEED=12; MIN=10; SPEEDUP=4; WAIT=90
T="$OUT/E4_timeline.txt"; : > "$T"; SNAP="$OUT/E4_snapshot.txt"; : > "$SNAP"
log() { echo "$(date -u +%H:%M:%S)  $*" | tee -a "$T"; }
TOKEN="$(grep '^INFLUX3_TOKEN=' token.env | cut -d= -f2)"      # read, never printed

q() {   # one number from InfluxDB (SQL, csv: header line + value line)
  curl -s -G "http://localhost:8181/api/v3/query_sql" -H "Authorization: Bearer $TOKEN" \
       --data-urlencode "db=nazare" --data-urlencode "format=csv" --data-urlencode "q=$1" | tail -1 | tr -d '\r'
}
offsets() {   # messages in a topic = sum of the end offsets of its partitions
  docker compose exec -T kafka kafka-get-offsets.sh --bootstrap-server kafka:9092 --topic "$1" 2>/dev/null |
    awk -F: '{s+=$3} END {print s+0}'
}
alerts() { docker compose logs --no-log-prefix webhook 2>/dev/null | grep '"message"'; }
snapshot() {   # $1 = label
  {
    echo "== $1 ($(date -u +%H:%M:%S))"
    printf 'kafka   '; for t in athlete.telemetry buoy.conditions ride.events heat.control metrics.window telemetry.late leaderboard; do
      printf '%s=%s ' "$t" "$(offsets nazare.$t)"; done; echo
    echo "influx  telemetry_rows=$(q 'SELECT COUNT(*) AS n FROM athlete_telemetry') buoy_rows=$(q 'SELECT COUNT(*) AS n FROM buoy_conditions') ride_rows=$(q 'SELECT COUNT(*) AS n FROM ride_score') window_rows=$(q 'SELECT COUNT(*) AS n FROM athlete_window') window_sum=$(q 'SELECT SUM("count") AS n FROM athlete_window') late_rows=$(q 'SELECT COUNT(*) AS n FROM late_event') leaderboard_rows=$(q 'SELECT COUNT(*) AS n FROM leaderboard')"
    echo "alerts  total=$(alerts | wc -l | tr -d ' ') hr_critical=$(alerts | grep -c hr_critical) signal_lost=$(alerts | grep -c signal_lost) hs_advisory=$(alerts | grep -c hs_advisory)"
    echo "engine  RestartCount=$(docker inspect -f '{{.RestartCount}}' nazare-scoring-engine) $(docker compose logs --no-log-prefix scoring-engine 2>/dev/null | grep 'stats' | tail -1)"
  } | tee -a "$SNAP" >> "$T"
}
verify() {   # $1 = output file
  docker compose --profile tools run --rm verify --seed $SEED --heat-minutes $MIN > "$1" 2>&1; local rc=$?
  echo "exit code: $rc" >> "$1"; log "verify -> $(grep -c '^\[PASS\]' "$1") PASS, $(grep -c '^\[FAIL\]' "$1") FAIL, exit $rc"
}

NOW=$(( $(date +%s) * 1000 )); T0=$(( (NOW + 15000 + 29999) / 30000 * 30000 ))
log "# E4 - the same heat twice: seed $SEED, $MIN min, speedup $SPEEDUP, --t0 $T0 in both copies; clean platform"
for copy in 1 2; do
  log "\$ docker compose --profile run run --rm simulator --seed $SEED --heat-minutes $MIN --speedup $SPEEDUP --t0 $T0   (copy $copy)"
  docker compose --profile run run --rm simulator --seed $SEED --heat-minutes $MIN --speedup $SPEEDUP --t0 $T0 > "$OUT/sim$copy.log" 2>&1
  log "copy $copy: $(grep -E '^heat ' "$OUT/sim$copy.log") | $(grep -E 'done:' "$OUT/sim$copy.log")"
  log "waiting $WAIT s for the last windows and writes"; sleep $WAIT
  if [ $copy = 1 ]; then
    log "\$ docker compose --profile tools run --rm verify --seed $SEED --heat-minutes $MIN   (after copy 1)"
    verify "$OUT/E4_verify_copy1.txt"; snapshot "after copy 1"
  else
    snapshot "after copy 2"
    log "\$ docker compose --profile tools run --rm verify --seed $SEED --heat-minutes $MIN   (after copy 2)"
    verify "$OUT/E4_verify_copy2.txt"
  fi
done
alerts > "$OUT/E4_webhook.txt"
docker compose logs --no-log-prefix scoring-engine 2>/dev/null | grep -E 'stats|heat|ERROR|WARN' > "$OUT/E4_engine.log"
log "end"
