FROM debian:bookworm-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ make libcurl4-openssl-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY . .

RUN make clean && make && make test

FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libcurl4 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN adduser --disabled-password --gecos "" iotuser \
    && mkdir -p /app/data \
    && chown -R iotuser:iotuser /app

WORKDIR /app/data

COPY --from=builder /src/drift_bench_iot /app/drift_bench_iot
COPY --from=builder /src/test_iot_client /app/test_iot_client
COPY docker_run.sh /app/docker_run.sh
RUN chmod +x /app/docker_run.sh

USER iotuser

ENV IOT_SERVER_URL=http://api:8000

ENTRYPOINT ["/app/docker_run.sh"]
