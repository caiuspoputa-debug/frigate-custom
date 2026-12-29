"""Read-only comparison worker. It receives copies of frames and no publisher."""
import logging
import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import cv2
import numpy as np
from frigate.const import MODEL_CACHE_DIR
from .recognizers import GalleryRecognizer
from .recheck import resolve

logger = logging.getLogger(__name__)


class IntelObserver:
    def __init__(self, camera, config):
        self.camera = camera
        self.cfg = config.face_recognition.model_copy(update={"custom_model":"intel","retry_diagnostics":False})
        self.min_area = config.cameras[camera].face_recognition.min_area
        self.pending = queue.Queue(1)
        self.last = 0.
        threading.Thread(target=self.worker,daemon=True,name="intel-observer").start()

    def offer(self, obj, frame, sample):
        now=time.monotonic()
        if (obj.get("camera")!=self.camera or obj.get("label")!="person" or
                obj.get("false_positive") or not obj.get("box") or now-self.last<1 or self.pending.full()):
            return
        self.last=now
        self.pending.put_nowait((tuple(obj["box"]),frame.copy(),sample))

    def worker(self):
        try:
            path=Path(MODEL_CACHE_DIR)/"facedet"
            for _ in range(180):
                if all((path/f).is_file() for f in ("facedet.onnx","landmarkdet.yaml")):
                    break
                time.sleep(1)
            det=cv2.FaceDetectorYN.create(str(path/"facedet.onnx"),"",(320,320),.7,.3)
            rec=GalleryRecognizer(SimpleNamespace(face_recognition=self.cfg))
            for _ in range(360):
                rec.build()
                if len(rec.mean_embs)>=2:
                    break
                time.sleep(.5)
            if len(rec.mean_embs)<2:
                raise RuntimeError("Gallery not ready")
            logger.info("INTEL_TEST ready labels=%d width=640 output=log_only",len(rec.mean_embs))
        except Exception as exc:
            logger.error("INTEL_TEST unavailable %s",type(exc).__name__)
            return
        while True:
            box,frame,sample=self.pending.get()
            try:
                self.evaluate(box,frame,det,rec,sample)
            except Exception as exc:
                logger.warning("INTEL_TEST skipped %s",type(exc).__name__)

    def evaluate(self,box,frame,det,rec,sample,primary=False):
        start=time.monotonic()
        src=cv2.cvtColor(frame,cv2.COLOR_YUV2BGR_I420)
        height,width=src.shape[:2]
        sizes=[]
        candidates_seen=[]
        def probe(cap):
            view=cv2.resize(src,(cap,max(1,round(height*cap/width))),interpolation=cv2.INTER_AREA) if cap else src
            h,w=view.shape[:2]
            det.setInputSize((w,h))
            faces=det.detect(view)[1]
            if faces is None:
                return None
            candidates=[]
            for item in faces:
                if not np.isfinite(item).all() or item[-1]<self.cfg.detection_threshold:
                    continue
                x,y,bw,bh=item[:4]*np.array([width/w,height/h]*2)
                if not (box[0]<=x+bw/2<box[2] and box[1]<=y+bh/2<box[3]):
                    continue
                a,b=max(0,int(x)),max(0,int(y))
                c,d=min(width,a+int(bw)),min(height,b+int(bh))
                if min(c-a,d-b)<16 or (c-a)*(d-b)<self.min_area:
                    continue
                pts=np.float32(item[4:14].reshape(5,2)*[width/w,height/h]-[a,b])
                candidates.append(((a,b,c,d),pts))
            if len(candidates)>1:
                return "ambiguous",None,None
            if not candidates:
                return None
            coords,pts=candidates[0]
            a,b,c,d=coords
            sizes.append((c-a,d-b))
            ranked=rec.rank(src[b:d,a:c],pts)
            candidates_seen.append((coords,ranked,getattr(rec,"runner_up","")))
            return coords,None,ranked
        match,route=resolve(probe,640,width,.70 if primary else .55,.3499999999999999 if primary else .25)
        if primary:
            return src,match,route,candidates_seen
        label,cos,margin=match[2] if match else ("-",0.,0.)
        w,h=sizes[-1] if sizes and route not in ("ambiguous","conflict") else (0,0)
        logger.info("INTEL_TEST route=%s candidate=%r cos=%.4f margin=%.4f total_ms=%.1f "
                    "sample=%s face_px=%dx%d area_px2=%d frame_px=%dx%d",
                    route,label,cos,margin,1000*(time.monotonic()-start),
                    sample,w,h,w*h,width,height)
