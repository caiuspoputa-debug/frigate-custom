FROM ghcr.io/blakeblackshear/frigate:0.18.4
COPY frigate/ /opt/frigate/frigate/
WORKDIR /opt/frigate
RUN python3 -m py_compile frigate/data_processing/common/face/model.py frigate/config/mqtt.py frigate/embeddings/onnx/face_embedding.py frigate/config/classification.py frigate/data_processing/real_time/face.py frigate/embeddings/maintainer.py
