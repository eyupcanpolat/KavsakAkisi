FROM grafana/grafana:12.3.1
USER root
RUN mkdir -p /opt/traffic-plugins && grafana cli --pluginsDir /opt/traffic-plugins plugins install grafana-clickhouse-datasource 4.23.5
ENV GF_PATHS_PLUGINS=/opt/traffic-plugins
USER 472
