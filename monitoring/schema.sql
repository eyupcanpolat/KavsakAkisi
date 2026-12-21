CREATE DATABASE IF NOT EXISTS traffic;

-- Kimlikler üreticiden gelir. Bir iletinin tekrar okunması sayıları değiştirmez.
CREATE TABLE IF NOT EXISTS traffic.records
(
    kind LowCardinality(String),
    run_id String,
    scenario LowCardinality(String),
    seed Int64,
    controller LowCardinality(String),
    junction_id LowCardinality(String),
    sim_s UInt32,
    id String,
    at_ms Int64,
    event_time DateTime64(3,'UTC') MATERIALIZED fromUnixTimestamp64Milli(at_ms),
    ingested DateTime64(3,'UTC') DEFAULT now64(3),
    origin LowCardinality(String),
    payload String,
    plan LowCardinality(String),
    phase Nullable(UInt16),
    direction String,
    level LowCardinality(String),
    vehicles Nullable(Float64),
    queue Nullable(Float64),
    waiting Nullable(Float64),
    speed Nullable(Float64),
    occupancy Nullable(Float64),
    processing_ms Nullable(Float64),
    delivery_ms Nullable(Float64),
    total_ms Nullable(Float64),
    quality LowCardinality(String),
    version UInt64
)
ENGINE = ReplacingMergeTree(version)
ORDER BY (kind,run_id,scenario,seed,controller,junction_id,id);

CREATE VIEW IF NOT EXISTS traffic.samples AS SELECT * FROM traffic.records FINAL WHERE kind='raw';
CREATE VIEW IF NOT EXISTS traffic.windows AS SELECT * FROM traffic.records FINAL WHERE kind='metrics';
CREATE VIEW IF NOT EXISTS traffic.decisions AS SELECT * FROM traffic.records FINAL WHERE kind='control';
CREATE VIEW IF NOT EXISTS traffic.actions AS SELECT * FROM traffic.records FINAL WHERE kind='action';
CREATE VIEW IF NOT EXISTS traffic.performance AS SELECT * FROM traffic.records FINAL WHERE kind='receipt';
CREATE VIEW IF NOT EXISTS traffic.events AS SELECT * FROM traffic.records FINAL WHERE kind='events';

CREATE VIEW IF NOT EXISTS traffic.results AS
SELECT run_id, scenario, seed, controller,
    JSONExtractString(payload,'experiment') AS experiment,
    JSONExtractString(payload,'conditions') AS conditions,
    JSONExtract(payload,'mean_waiting_s','Nullable(Float64)') AS wait_s,
    JSONExtract(payload,'mean_duration_s','Nullable(Float64)') AS duration_s,
    JSONExtract(payload,'mean_queue_vehicles','Nullable(Float64)') AS avg_queue,
    JSONExtract(payload,'active_veh_h','Nullable(Float64)') AS flow,
    JSONExtract(payload,'mean_speed_m_s','Nullable(Float64)') AS velocity,
    JSONExtract(payload,'total_stops','Nullable(UInt32)') AS stops,
    JSONExtract(payload,'co2_total_kg','Nullable(Float64)') AS co2,
    JSONExtract(payload,'arrived','Nullable(UInt32)') AS arrived,
    JSONExtract(payload,'unfinished','Nullable(UInt32)') AS unfinished,
    total_ms
FROM traffic.records FINAL WHERE kind='result';

CREATE VIEW IF NOT EXISTS traffic.comparison AS
SELECT r.*,
  100 * (r.wait_s - b.wait_s) / nullIf(b.wait_s,0) AS wait_pct,
  100 * (r.duration_s - b.duration_s) / nullIf(b.duration_s,0) AS duration_pct,
  100 * (r.avg_queue - b.avg_queue) / nullIf(b.avg_queue,0) AS queue_pct,
  100 * (r.co2 - b.co2) / nullIf(b.co2,0) AS co2_pct,
  100 * (r.flow - b.flow) / nullIf(b.flow,0) AS flow_pct
FROM traffic.results r
INNER JOIN traffic.results b ON r.experiment=b.experiment AND r.conditions=b.conditions
  AND r.scenario=b.scenario AND r.seed=b.seed
WHERE b.controller='fixed' AND r.controller!='fixed' AND r.conditions!='';

CREATE VIEW IF NOT EXISTS traffic.runs AS
SELECT run_id, scenario, controller, seed, max(sim_s) AS second,
    maxIf(event_time,kind='raw') AS last_sample,
    maxIf(event_time,kind='events' AND JSONExtractString(payload,'event_type')='run_start') AS started,
    countIf(kind='events' AND JSONExtractString(payload,'event_type')='run_end') AS ended,
    countIf(kind='events' AND JSONExtractString(payload,'event_type')='run_end' AND NOT JSONExtractBool(payload,'success')) AS failed
FROM traffic.records FINAL WHERE kind IN ('events','raw')
GROUP BY run_id,scenario,controller,seed HAVING countIf(kind='raw')>0;
