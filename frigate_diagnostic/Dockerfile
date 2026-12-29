FROM ghcr.io/blakeblackshear/frigate:0.18.4
WORKDIR /opt/frigate
COPY diagnostic.py /opt/frigate/diagnostic.py
RUN python3 -m py_compile /opt/frigate/diagnostic.py
HEALTHCHECK NONE
ENTRYPOINT ["python3","-u","/opt/frigate/diagnostic.py"]
CMD []
