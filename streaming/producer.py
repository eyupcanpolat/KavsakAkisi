"""TraCI aboneliklerini tek kavşak mesajına dönüştürür."""
import json
import time
import uuid
from contextlib import contextmanager

from streaming.schemas import BROKER, CONFIG, TOPICS, encode, utc


def lane_measurements(junction, lanes):
    import traci
    from traci import constants as tc

    result = []
    seen = set()
    for lane, length in lanes.items():
        data = traci.lane.getSubscriptionResults(lane)
        ids = data[tc.LAST_STEP_VEHICLE_ID_LIST]
        if seen.intersection(ids):
            raise ValueError(f"Birden fazla şeritte aynı araç: {junction}")
        seen.update(ids)
        edge = lane.rsplit("_", 1)[0]
        result.append(dict(lane_id=lane, edge_id=edge, approach_id=CONFIG["approaches"][junction][edge],
                           length_m=length, vehicle_count=len(ids),
                           halted_count=data[tc.LAST_STEP_VEHICLE_HALTING_NUMBER],
                           waiting_time_s=data[tc.VAR_WAITING_TIME],
                           mean_speed_m_s=data[tc.LAST_STEP_MEAN_SPEED] if ids else None,
                           occupancy_pct=100 * data[tc.LAST_STEP_OCCUPANCY]))
    return result


def measurement(base, second, junction, signal, plan, phase, state, totals, lanes, active):
    cars, halted, speed, waiting, occupancy = totals
    return base | dict(event_id=f"{base['run_id']}:{junction}:{second}", simulation_step=second,
                       simulation_time_s=second, produced_at_utc=utc(), junction_id=junction,
                       signal_id=signal, current_plan=plan, current_phase=phase, phase_state=state,
                       vehicle_count=len(cars), halted_count=halted, waiting_time_s=waiting,
                       mean_speed_m_s=speed, occupancy_pct=occupancy, lanes=lanes, incident_active=active)


class Sender:
    def __init__(self, broker=BROKER):
        from confluent_kafka import Producer
        self.sent = self.acked = 0
        self.errors = []
        self.client = Producer({"bootstrap.servers": broker, "enable.idempotence": True,
                                "acks": "all", "retries": 5, "delivery.timeout.ms": 15000,
                                "request.timeout.ms": 5000, "linger.ms": 5})
        try:
            metadata = self.client.list_topics(timeout=8)
        except Exception as exc:
            raise RuntimeError(f"Kafka bağlantısı kurulamadı ({broker}): {exc}") from exc
        for topic in TOPICS.values():
            if topic not in metadata.topics or not metadata.topics[topic].partitions:
                raise RuntimeError(f"Kafka topic hazır değil: {topic}")

    def delivered(self, error, message):
        if error:
            self.errors.append(str(error))
        else:
            self.acked += 1

    def send(self, topic, key, record):
        self.client.poll(0)
        if self.errors:
            raise RuntimeError(f"Kafka teslimat hatası: {self.errors[0]}")
        self.sent += 1
        self.client.produce(TOPICS[topic], key=key.encode(), value=encode(record),
                            on_delivery=self.delivered)

    def flush(self):
        pending = self.client.flush(18)
        if pending or self.errors or self.sent != self.acked:
            raise RuntimeError(f"Kafka teslimatı eksik: {self.acked}/{self.sent}, {self.errors[:1]}")


class TrafficStream:
    def __init__(self, scenario, config, broker=BROKER):
        self.base = dict(schema_version=1, run_id=uuid.uuid4().hex, scenario=scenario,
                         seed=config["seed"], control_method=config.get("control_method","fixed"), total_steps=config["seconds"])
        self.second = self.raw = self.events = 0
        self.sender = Sender(broker)
        self.feedback = {}
        self.sent_at = {}
        self.control_stats = {}

    def event(self, name, second, lane=None, success=True):
        key = self.base["run_id"]
        record = self.base | dict(event_type=name, event_id=f"{key}:{name}:{second}",
                                  simulation_time_s=second, affected_lane=lane,
                                  event_timestamp_utc=utc(), success=success)
        if name == "run_end":
            record.update(feedback=list(self.feedback.values()), control_stats=self.control_stats)
        self.sender.send("events", key, record)
        self.events += 1

    def window_boundary(self, second, callback):
        if second % CONFIG["window_seconds"] == 0 or second == self.base["total_steps"]:
            self.sender.flush()
            callback(self.base["run_id"], second)

    def publish(self, second, junction, signal, plan, phase, state, totals, lanes, active):
        self.second = second
        record = measurement(self.base, second, junction, signal, plan, phase, state, totals,
                             lane_measurements(junction, lanes), active)
        if self.base["control_method"] == "threshold":
            self.sent_at[junction] = time.monotonic_ns()
            if junction in self.feedback:
                record["feedback"] = self.feedback.pop(junction)
        self.sender.send("raw", f"{self.base['run_id']}:{junction}", record)
        self.raw += 1


@contextmanager
def session(folder, scenario, config):
    start = time.monotonic()
    stats = {"success": False}
    stream = None
    try:
        stream = TrafficStream(scenario, config)
        stats.update(stream.base)
        print(f"Kafka koşusu {stream.base['run_id']} | {folder}")
        stream.event("run_start", 0)
        try:
            yield stream
            stream.sender.flush()
        except BaseException:
            stream.event("run_end", stream.second, success=False)
            raise
        else:
            stream.event("run_end", stream.second)
        finally:
            stream.sender.flush()
        stats["success"] = True
    except BaseException as error:
        stats["error"] = str(error)
        raise
    finally:
        if stream:
            elapsed = time.monotonic() - start
            sender = stream.sender
            stats.update(produced=sender.sent, acknowledged=sender.acked, unconfirmed=sender.sent-sender.acked,
                         raw=stream.raw, events=stream.events, elapsed_s=elapsed,
                         raw_per_s=stream.raw/elapsed, errors=sender.errors)
            print(f"Kafka onayı {sender.acked}/{sender.sent}")
        (folder / "producer.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
