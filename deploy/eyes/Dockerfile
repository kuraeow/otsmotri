FROM ghcr.io/immich-app/immich-machine-learning:v3.4.3-openvino
RUN /usr/local/bin/pip install --no-cache-dir --no-deps --target /pc-ov openvino==2026.5.1 openvino-telemetry==2026.5.1
ENV PYTHONPATH=/pc-ov HOME=/tmp
WORKDIR /models
COPY *.bin *.xml ./
HEALTHCHECK NONE
ENTRYPOINT ["/opt/venv/bin/python","-Bu"]
