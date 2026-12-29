FROM ghcr.io/blakeblackshear/frigate:0.18.4
WORKDIR /opt/frigate
COPY frigate/ /opt/frigate/frigate/
COPY standalone.py /opt/frigate/standalone.py
ENTRYPOINT ["python3","/opt/frigate/standalone.py"]
CMD []
