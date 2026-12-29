FROM ghcr.io/blakeblackshear/frigate:0.18.4
WORKDIR /opt/frigate
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
COPY multi.py /opt/frigate/multi.py
RUN python3 -m py_compile multi.py
HEALTHCHECK --interval=30s --timeout=5s --start-period=15m --retries=4 CMD test -f /tmp/multi-ready || exit 1
ENTRYPOINT ["python3","-u","/opt/frigate/multi.py"]
CMD []
