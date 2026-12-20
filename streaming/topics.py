from confluent_kafka import KafkaError, KafkaException
from confluent_kafka.admin import AdminClient, NewTopic

from streaming.schemas import BROKER, CONFIG, TOPICS


def main():
    admin = AdminClient({"bootstrap.servers": BROKER})
    topics = [NewTopic(name, num_partitions=CONFIG["partitions"], replication_factor=1,
                       config={"retention.ms": str(CONFIG["retention_ms"])})
              for name in TOPICS.values()]
    for name, future in admin.create_topics(topics, request_timeout=30).items():
        try:
            future.result()
        except KafkaException as exc:
            if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise
        print(name, flush=True)
    metadata = admin.list_topics(timeout=15)
    for name in TOPICS.values():
        if len(metadata.topics[name].partitions) != CONFIG["partitions"]:
            raise RuntimeError(f"Partition sayısı beklenenden farklı: {name}")


if __name__ == "__main__":
    main()
