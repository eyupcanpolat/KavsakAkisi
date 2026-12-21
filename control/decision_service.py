import json
import signal
from pathlib import Path

from confluent_kafka import Consumer
from control.threshold import Policy
from streaming.producer import Sender
from streaming.schemas import BROKER, CONFIG, TOPICS


def main():
    running = True
    ready = Path("/tmp/decision-ready")
    ready.unlink(missing_ok=True)

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    policy = Policy()
    sender = Sender()
    client = Consumer({"bootstrap.servers": BROKER, "group.id":"threshold-v1",
                       "session.timeout.ms":10000, "heartbeat.interval.ms":2500,
                       "auto.offset.reset":"earliest", "enable.auto.commit":False})
    client.subscribe([TOPICS["metrics"]])
    try:
        while running:
            msg = client.poll(1)
            if len(client.assignment()) == CONFIG["partitions"]:
                ready.touch()
            else:
                ready.unlink(missing_ok=True)
            if msg is None:
                policy.expire()
                continue
            if msg.error():
                raise RuntimeError(msg.error())
            try:
                metric = json.loads(msg.value())
                decision = policy.decide(metric)
                if decision is None and metric.get('control_method') == 'threshold':
                    print('Ignored metric',msg.partition(),msg.offset(),flush=True)
            except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError) as exc:
                print("Invalid metric", msg.offset(), exc, flush=True)
                decision = None
            if decision:
                sender.send("control", f"{decision['run_id']}:{decision['junction_id']}", decision)
                sender.flush()
                print(decision["decision_id"], decision["decision_type"], flush=True)
            client.commit(message=msg, asynchronous=True)
    finally:
        ready.unlink(missing_ok=True)
        client.close()


if __name__ == "__main__":
    main()
