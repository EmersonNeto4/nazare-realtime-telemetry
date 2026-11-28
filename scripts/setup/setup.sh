#!/usr/bin/env bash
# Idempotent set-up of the InfluxDB side of the platform, run by compose.yaml as two one-shot jobs.
#
#   setup.sh db       create the database and the three tables that the alarm triggers watch
#   setup.sh alarms   install the plugin packages and create the Processing Engine triggers
#
# The jobs use the same image as the server, so the influxdb3 CLI is the server's own. Host and token come from
# the environment (INFLUXDB3_HOST_URL from compose.yaml, INFLUXDB3_AUTH_TOKEN from token.env); no secret is passed
# on a command line. Every step can be repeated: "docker compose up" runs the jobs again.
set -u

DB="${INFLUX_DATABASE:-nazare}"
WEBHOOK="${WEBHOOK_URL:-http://webhook:8080/alert}"
PLUGINS="gh:influxdata"

# Run a command and report the outcome. "already exists" counts as success, so that the script can be repeated.
run() {
  local out rc
  out="$("$@" 2>&1)"; rc=$?
  if [ "$rc" -eq 0 ]; then echo "ok       $*"; [ -n "$out" ] && echo "$out" | sed "s/^/         /"; return 0; fi
  if echo "$out" | grep -qi "already exist"; then echo "exists   $*"; return 0; fi
  echo "FAILED   ($rc) $*" >&2; echo "$out" | sed "s/^/         /" >&2; return "$rc"
}

table_exists() { influxdb3 query --database "$DB" "SELECT 1 FROM \"$1\" LIMIT 1" >/dev/null 2>&1; }

# A table is created with its tag columns only. The field columns and their types come from the first write, so the
# contract of section 4.4 stays in one place (your Telegraf configuration).
ensure_table() {  # name tag,tag,...
  if table_exists "$1"; then echo "exists   table $1"; else run influxdb3 create table "$1" --database "$DB" --tags "$2"; fi
}

do_db() {
  if influxdb3 show databases 2>/dev/null | grep -qw "$DB"; then echo "exists   database $DB"; else run influxdb3 create database "$DB" || return 1; fi
  # A "table:" trigger is attached to a table, so the tables must exist before the triggers are created.
  ensure_table athlete_telemetry athlete_id,heat_id,phase || return 1
  ensure_table athlete_window    athlete_id,heat_id       || return 1
  ensure_table buoy_conditions   buoy_id                  || return 1
  echo "database $DB is ready"
}

do_alarms() {
  # The plugins are downloaded from GitHub and their Python packages from PyPI: this job needs internet access.
  # In 3.12 a failed package installation can still be answered with HTTP 200: check the server log if an alarm never fires.
  run influxdb3 install package "influxdata-plugin-utils>=0.3.0" requests httpx twilio || return 1
  run influxdb3 create trigger --database "$DB" --path "$PLUGINS/notifier/notifier_plugin.py" \
      --trigger-spec "request:notify" notifier || return 1

  # The three alarms of section 4.5 (decision D11). Each one is a data-write trigger on one table: the plugin
  # counts consecutive breaches per row identifier (measurement:field:level:<every tag>=<value>), alerts when the
  # count reaches trigger_count and then starts counting again from 0, so a long breach alerts more than once.
  # The text goes through the notifier to the webhook as {"message": "<text>"}; $row names the athlete or buoy.
  # No commas in a text: the comma separates the trigger arguments.
  threshold hr_critical athlete_telemetry 'hr_bpm>185-CRITICAL' 10 \
      '[$level] hr_critical: FC acima de 185 bpm em $trigger_count leituras seguidas (ultima $actual) em $row' || return 1
  threshold signal_lost athlete_window 'count<20-ERROR' 1 \
      '[$level] signal_lost: menos de 20 leituras numa janela de 30 s (count $actual) em $row' || return 1
  threshold hs_advisory buoy_conditions 'hs_m>8-WARN' 3 \
      '[$level] hs_advisory: altura significativa acima de 8 m em $trigger_count leituras seguidas da boia (ultima $actual m) em $row' || return 1
  echo "alarms are ready"
}

# One threshold trigger of the threshold_deadman_checks plugin, fired by every write to the table it watches.
threshold() {  # name table field_condition trigger_count notification_text
  run influxdb3 create trigger --database "$DB" \
      --path "$PLUGINS/threshold_deadman_checks/threshold_deadman_checks_plugin.py" \
      --trigger-spec "table:$2" \
      --trigger-arguments "measurement=$2,field_conditions=$3,senders=http,trigger_count=$4,http_webhook_url=$WEBHOOK,notification_text=$5" \
      "$1"
}

case "${1:-}" in
  db)     do_db ;;
  alarms) do_alarms ;;
  *)      echo "usage: setup.sh db|alarms" >&2; exit 2 ;;
esac
