FROM python:3.11.14-slim-bookworm AS base
WORKDIR /app
COPY requirements-streaming.txt .
RUN pip install --no-cache-dir -r requirements-streaming.txt

FROM base AS client
COPY config config
COPY streaming streaming
COPY control control
CMD ["python", "-m", "streaming.topics"]

FROM client AS monitor
COPY monitoring/*.py ./monitoring/
CMD ["python", "-m", "monitoring.sink"]

FROM base AS simulation
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends \
    libx11-6 libxext6 libxrender1 libgl1 libexpat1 libatomic1 && sumo --version
COPY config config
COPY streaming streaming
COPY control control
COPY *.py ./
COPY examples examples
ENTRYPOINT ["python", "pilot.py"]
CMD ["--scenario", "S1", "--kafka"]
