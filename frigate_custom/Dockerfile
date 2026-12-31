FROM ghcr.io/blakeblackshear/frigate:0.18.4@sha256:8fb6d291e58e6ace8bf597a88090b54a4227f01f52573f3c7aec421e3de9821b
LABEL org.opencontainers.image.source="https://github.com/caiuspoputa-debug/frigate-custom" \
      org.opencontainers.image.title="Frigate Custom Autonomous" \
      org.opencontainers.image.description="Frigate Custom Autonomous for Home Assistant on amd64" \
      io.hass.name="Frigate Custom Autonomous" io.hass.arch="amd64" io.hass.type="addon"
WORKDIR /opt/frigate
COPY frigate/ /opt/frigate/frigate/
COPY standalone.py /opt/frigate/standalone.py
ENTRYPOINT ["python3","/opt/frigate/standalone.py"]
CMD []
