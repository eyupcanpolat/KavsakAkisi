"""Yalnız ClickHouse yazımı başarılı olduktan sonra Kafka offset'ini ilerlet."""
import json
import time
from pathlib import Path

from monitoring.model import insert, transform
from streaming.schemas import BROKER, TOPICS, encode


def parse(kind, value, position, broker_ms):
    try:
        m = json.loads(value)
        if not isinstance(m,dict):
            raise ValueError("JSON")
        return list(transform(kind,m))
    except (TypeError,ValueError,ArithmeticError,KeyError,IndexError,AttributeError,RecursionError) as error:
        return [dict(kind="invalid", id=position, at_ms=max(0,broker_ms), version=2,
                     origin="kafka",payload=encode(dict(reason=str(error)[:200],topic=kind)).decode())]


def main():
    from confluent_kafka import Consumer
    names = {v:k for k,v in TOPICS.items()}
    client = Consumer({"bootstrap.servers":BROKER,"group.id":"traffic-clickhouse-v1",
        "enable.auto.commit":False,"auto.offset.reset":"earliest","session.timeout.ms":10000})
    client.subscribe(list(names))
    try:
        heartbeat = 0
        while True:
            messages = client.consume(2500,timeout=1)
            rows = []
            for msg in messages:
                if msg.error():
                    raise RuntimeError(msg.error())
                pos = f"{msg.topic()}:{msg.partition()}:{msg.offset()}"
                rows.extend(parse(names[msg.topic()],msg.value(),pos,msg.timestamp()[1]))
            if messages:
                insert(rows)
                client.commit(asynchronous=False)
                print(f"Kafka {len(messages)} / ClickHouse {len(rows)}",flush=True)
            if client.assignment() and time.monotonic() >= heartbeat:
                info = client.list_topics(timeout=5)
                if not info.brokers:
                    raise RuntimeError("Kafka üstverisi alınamadı")
                now = time.time_ns()//1000000
                insert([dict(kind="health",origin="kafka",id="collector",at_ms=now,
                             version=now,payload=encode(dict(brokers=len(info.brokers))).decode())])
                heartbeat = time.monotonic()+15
            if client.assignment():
                Path("/tmp/ready").touch()
    finally:
        client.close()


if __name__=="__main__":
    main()
