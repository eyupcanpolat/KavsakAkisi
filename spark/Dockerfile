FROM apache/spark:3.5.7-scala2.12-java17-python3-ubuntu
USER root
WORKDIR /app
COPY requirements-streaming.txt .
RUN pip3 install --no-cache-dir --target=/app/client -r requirements-streaming.txt
RUN set -eu; cd /opt/spark/jars; for jar in \
    org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.7/spark-sql-kafka-0-10_2.12-3.5.7.jar \
    org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.7/spark-token-provider-kafka-0-10_2.12-3.5.7.jar \
    org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar \
    org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar; do \
    curl -fsSLO --retry 3 "https://repo.maven.apache.org/maven2/$jar"; done
RUN mkdir /state && chown 185:0 /state
COPY config config
COPY streaming streaming
COPY spark/streaming_job.py .
ENV PYTHONPATH=/app:/app/client PYSPARK_PYTHON=python3
USER 185
ENTRYPOINT ["/opt/spark/bin/spark-submit","--master","local[2]","--driver-memory","1g","/app/streaming_job.py"]
