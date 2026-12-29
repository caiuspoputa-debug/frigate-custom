"""Optional, isolated gallery recognizers for Custom."""
import hashlib
import logging
from pathlib import Path
import threading
import time
import cv2
import numpy as np
import requests
from frigate.const import MODEL_CACHE_DIR
from .model import ArcFaceRecognizer, FaceRecognizer

logger = logging.getLogger(__name__)
session = requests.Session()
session.trust_env = False
intel = "https://storage.openvinotoolkit.org/repositories/open_model_zoo/2023.0/models_bin/1/face-reidentification-retail-0095/FP32/face-reidentification-retail-0095."
models = {
    "sface.onnx": ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx","0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
    "intel.xml": (intel+"xml","d5adadadf98f45459bf740b0d5cb425b029ef81133280d3b4f9d0ba0d565b8e21b834c3d030448b8926d849340a8ca7a"),
    "intel.bin": (intel+"bin","953bb75f16d4e7faa0a19700871e6107726cb83e0e062215a841848335694a1e274c61efacab81b4d240d935fe30efda"),
}

def fetch(cache, files):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (source, expected) in models.items():
        if name not in files:
            continue
        dest = cache/name
        def valid(p):
            h = hashlib.sha256() if len(expected)==64 else hashlib.sha384()
            with p.open("rb") as f:
                for block in iter(lambda: f.read(1048576), b""):
                    h.update(block)
            return h.hexdigest() == expected
        if dest.is_file() and valid(dest):
            continue
        logger.info("Custom download %s", name)
        tmp = dest.with_suffix(".partial")
        for attempt in range(3):
            try:
                with session.get(source, stream=True, timeout=(15,90)) as response:
                    response.raise_for_status()
                    with tmp.open("wb") as fd:
                        for chunk in response.iter_content(1048576):
                            fd.write(chunk)
                            if fd.tell()>270000000:
                                raise ValueError("Oversize model")
                if not valid(tmp):
                    raise ValueError("Checksum mismatch")
                tmp.replace(dest)
                break
            except Exception:
                if attempt==2:
                    raise
                time.sleep(3)


def unit(x):
    v = np.asarray(x, dtype=np.float32).reshape(-1).copy()
    norm = np.linalg.norm(v)
    if not np.isfinite(norm) or norm < 1e-10:
        raise ValueError("Invalid output")
    return v/norm


def target(img, pts, intel_mode):
    coords = np.float32([[38.2946,51.6963],[73.5318,51.5014],[56.0252,71.7366],
                         [41.5493,92.3655],[70.7299,92.2041]])
    side = 112
    if intel_mode:
        side = 128
        coords = side*np.float32([[.31556875,.4615741],[.68262292,.4615741],
                                  [.5002625,.64050536],[.34947188,.82469196],[.65343646,.82469196]])
    m, _ = cv2.estimateAffinePartial2D(pts, coords, method=cv2.LMEDS)
    if m is None:
        raise ValueError("Landmark transform")
    return cv2.warpAffine(img,m,(side,side))



class GalleryRecognizer(ArcFaceRecognizer):
    def __init__(self, config):
        FaceRecognizer.__init__(self, config)
        self.mean_embs = {}
        self.model_builder_queue = None
        self.intel = config.face_recognition.custom_model == "intel"
        self.lock = threading.RLock()
        cache = Path(MODEL_CACHE_DIR)/"custom_models"
        fetch(cache, ("intel.xml","intel.bin") if self.intel else ("sface.onnx",))
        if self.intel:
            import openvino as ov
            self.net = ov.Core().compile_model(str(cache/"intel.xml"), "CPU",
                {"PERFORMANCE_HINT":"LATENCY", "INFERENCE_PRECISION_HINT":"f32",
                 "INFERENCE_NUM_THREADS":2})
        else:
            self.net = cv2.FaceRecognizerSF.create(str(cache/"sface.onnx"), "")

    def align_face(self, img, w, h):
        with self.lock:
            ok, landmarks = self.landmark_detector.fit(
                cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),np.array([(0,0,w,h)]))
        if not ok:
            raise ValueError("No landmarks")
        p = landmarks[0][0]
        pts = np.float32([p[36:42].mean(0),p[42:48].mean(0),p[30],p[48],p[54]])
        return target(img,pts,self.intel)

    def face_embedder(self, batch):
        with self.lock:
            aligned = batch[0]
            raw = (self.net([cv2.dnn.blobFromImage(aligned)])[0] if self.intel
                   else self.net.feature(aligned))
            return [raw.reshape(-1).copy()]

    def rank(self, face_image, points=None):
        if not self.mean_embs:
            self.build()
        if len(self.mean_embs)<2:
            return None
        try:
            aligned = (target(face_image,points,self.intel) if points is not None
                       else self.align_face(face_image,face_image.shape[1],face_image.shape[0]))
            v = unit(self.face_embedder([aligned])[0])
            scores = sorted(((float(unit(ref)@v),label) for label,ref in self.mean_embs.items()),
                            reverse=True)
        except (ValueError,cv2.error):
            return None
        (cos,label),(second,self.runner_up) = scores[:2]
        cfg = self.config.face_recognition
        margin = cos-second
        if cfg.retry_diagnostics:
            logger.info("FACE_DIAG model=%s cos=%.5f margin=%.5f",cfg.custom_model,cos,margin)
        return label,min(1.0,cos),margin

    def classify(self, face_image, points=None):
        ranked = self.rank(face_image,points)
        if ranked is None:
            return None
        label,cos,margin = ranked
        cfg = self.config.face_recognition
        if (cfg.custom_min_cosine is None or cfg.custom_min_margin is None or
            cos<cfg.custom_min_cosine or margin<=cfg.custom_min_margin):
            return None
        # The downstream Custom thresholds are also on the raw cosine scale.
        return label,min(1.0,cos)
