-- Dashboard "Nazare heat - live" (dashboard/nazare.json, uid nazare-heat): the SQL of every panel (section 4.6).
-- Data source: nazare-influxdb (InfluxDB 3, SQL over Flight SQL), database nazare.
--
-- Grafana macros, expanded by Grafana before the query reaches InfluxDB:
--   $__timeFilter(col)  ->  col >= '<from>' AND col <= '<to>'   (the time picker; default now-30m .. now+10m)
--   $athlete            ->  the athlete chosen in the variable at the top of the dashboard
-- To try a query in Explorer (http://localhost:8888), use the "Explorer" version below each one.
--
-- Why the default range ends at now+10m: the simulator starts the heat at "now" (t0), but with --speedup 4 it
-- sends 10 minutes of event time in 2.5 minutes, so the last readings carry event times up to ~8 minutes in the
-- future (DECISIONS #14).

-- ---------------------------------------------------------------------------------------- variable $athlete
-- Read from the data, not a fixed list: nothing depends on the seed.
SELECT DISTINCT athlete_id FROM athlete_telemetry ORDER BY athlete_id;


-- ---------------------------------------------------------------------------------------- 1. Leaderboard atual (table)
-- One row per athlete, latest state only. The leaderboard is stamped on arrival and every update is a new row
-- (D9), so the current standing is the latest row of each athlete. No time filter: the current state must not
-- depend on the time picker. Scores are carried in tenths (x10) and shown in points.
SELECT pos AS "Pos.", athlete_id AS "Atleta", total_x10 / 10.0 AS "Total", best_x10 / 10.0 AS "Melhor",
       rides_counted AS "Ondas contadas"
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY athlete_id ORDER BY time DESC) AS rn FROM leaderboard)
WHERE rn = 1
ORDER BY pos;
-- Explorer: the same query (it has no macros).


-- ---------------------------------------------------------------------------------------- 2. FC e máximo de 30 s (time series)
-- A: every heart-rate reading of the selected athlete (2 Hz).
SELECT time, hr_bpm AS "FC (bpm)"
FROM athlete_telemetry
WHERE athlete_id = '$athlete' AND $__timeFilter(time)
ORDER BY time;
-- Explorer:
-- SELECT time, hr_bpm FROM athlete_telemetry WHERE athlete_id = 'a01' AND time >= now() - INTERVAL '30 minutes' ORDER BY time;

-- B: the 30 s maximum of the same athlete (athlete_window, stamped at window_start; drawn as a step).
--    An empty window (count = 0) has no hr_max and leaves a gap.
SELECT time, hr_max AS "FC máx. 30 s"
FROM athlete_window
WHERE athlete_id = '$athlete' AND $__timeFilter(time)
ORDER BY time;
-- Explorer:
-- SELECT time, hr_max FROM athlete_window WHERE athlete_id = 'a01' AND time >= now() - INTERVAL '30 minutes' ORDER BY time;


-- ---------------------------------------------------------------------------------------- 3. Altura significativa (time series)
-- Buoy b01, every 5 s. The panel draws the 8 m limit of the hs_advisory alarm.
SELECT time, hs_m AS "Hs (m)"
FROM buoy_conditions
WHERE $__timeFilter(time)
ORDER BY time;
-- Explorer:
-- SELECT time, hs_m FROM buoy_conditions WHERE time >= now() - INTERVAL '30 minutes' ORDER BY time;


-- ---------------------------------------------------------------------------------------- 4. Late events por atleta (bar chart)
-- Readings that arrived after their window had closed. The LEFT JOIN with the athletes of the leaderboard keeps
-- athletes without late events, with 0 (no bar would read as "no data").
SELECT a.athlete_id AS "Atleta", COUNT(l.athlete_id) AS "Late events"
FROM (SELECT DISTINCT athlete_id FROM leaderboard) a
LEFT JOIN late_event l ON l.athlete_id = a.athlete_id AND $__timeFilter(l.time)
GROUP BY a.athlete_id
ORDER BY a.athlete_id;
-- Explorer:
-- SELECT a.athlete_id, COUNT(l.athlete_id) AS late_events FROM (SELECT DISTINCT athlete_id FROM leaderboard) a
--   LEFT JOIN late_event l ON l.athlete_id = a.athlete_id GROUP BY a.athlete_id ORDER BY a.athlete_id;
