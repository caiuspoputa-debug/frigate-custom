"""Intel decisions on fresh tracked frames. Large only writes to the review store."""
import json
import logging
import queue
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import cv2
from frigate.const import FACE_DIR, MODEL_CACHE_DIR
from .observer import IntelObserver
from .recognizers import GalleryRecognizer
from .journal import Store,serve
from .policy import Pair
from .recent import Recent

log=logging.getLogger(__name__)

class Primary(IntelObserver):
    def __init__(self,camera,config,large):
        self.camera=camera
        self.cfg=config.face_recognition.model_copy(update={"custom_model":"intel","retry_diagnostics":False})
        self.min_area=config.cameras[camera].face_recognition.min_area
        self.tracks={}
        self.large=large
        self.tasks=queue.Queue(4)
        self.store=Store("/data/face-review.sqlite")
        self.recent=Recent(FACE_DIR, self.cfg.save_attempts, camera)
        self.server=serve(self.store, recent=self.recent)
        self.rec=None
        self.generation=0
        cv2.setNumThreads(2)
        threading.Thread(target=self.compare,daemon=True).start()
        self.rebuild()

    def rebuild(self):
        self.generation+=1
        self.rec=None
        self.tracks.clear()
        threading.Thread(target=self.prepare,args=(self.generation,),daemon=True).start()

    def prepare(self,generation):
        try:
            path=Path(MODEL_CACHE_DIR)/"facedet"
            for _ in range(180):
                if all((path/f).is_file() for f in ("facedet.onnx","landmarkdet.yaml")):
                    break
                time.sleep(1)
            det=cv2.FaceDetectorYN.create(str(path/"facedet.onnx"),"",(320,320),.7,.3)
            rec=GalleryRecognizer(SimpleNamespace(face_recognition=self.cfg))
            for _ in range(360):
                if self.generation!=generation:
                    return
                rec.build()
                if len(rec.mean_embs)>=2:
                    self.det=det
                    self.rec=rec
                    log.info("INTEL_PRIMARY ready camera=%s labels=%d cos=0.70 margin=0.35 frames=2 large=journal_only",
                             self.camera,len(rec.mean_embs))
                    return
                time.sleep(.5)
            raise RuntimeError("Gallery unavailable")
        except Exception:
            log.exception("INTEL_PRIMARY offline, access disabled")

    def compare(self):
        while True:
            key,crop=self.tasks.get()
            try:
                start=time.monotonic()
                result=self.large.classify(crop)
                if result:
                    name,score=result
                    ms=round((time.monotonic()-start)*1000,1)
                    if score<=self.cfg.unknown_score:
                        name=None
                    self.store.update(key,"large",json.dumps(dict(name=name,score=float(score),ms=ms)))
                    log.info("LARGE_DIAG review=%s candidate=%r score=%.3f ms=%.1f",key,name,score,ms)
            except Exception:
                log.exception("Large diagnostic unavailable")

    def needs(self,obj):
        if (obj.get("camera")!=self.camera or obj.get("label")!="person" or
                obj.get("false_positive",True) or obj.get("end_time") is not None or
                not obj.get("id") or not obj.get("box") or self.rec is None):
            return False
        track=self.tracks.get(obj["id"])
        return not track or time.time()>=track.due

    def inspect(self,obj,frame):
        if not self.needs(obj):
            return
        ts=float(obj.get("frame_time") or 0)
        track=self.tracks.setdefault(obj["id"],Pair())
        if not track.accept_frame(ts,time.time()):
            return
        start=time.monotonic()
        src,match,route,seen=self.evaluate(obj["box"],frame,self.det,self.rec,0,True)
        elapsed=round(1000*(time.monotonic()-start),1)
        rank=match[2] if match else None
        pair=track.observe(ts,time.time(),rank,self.cfg.retry_unknown_seconds or 1,
                           max(10,self.cfg.retry_known_seconds))
        if not seen and not match and route!="ambiguous":
            log.debug("INTEL_PRIMARY no usable face")
            return
        coords,best,second=seen[-1] if seen else ((0,0,0,0),None,"")
        a,b,c,d=coords
        crop=src[b:d,a:c].copy()
        status="pair" if pair else ("first" if track.first else "rejected")
        info=dict(camera=self.camera,event=obj["id"],frame_time=ts,route=route,status=status,
                  name=rank[0] if rank else None,best=best[0] if best else None,second=second,
                  cos=float(best[1]) if best else 0.,margin=float(best[2]) if best else 0.,
                  ms=elapsed,w=c-a,h=d-b)
        def jpg(image):
            ok,buf=cv2.imencode(".jpg",image,[cv2.IMWRITE_JPEG_QUALITY,85])
            if not ok:
                raise ValueError("JPEG")
            return buf.tobytes()
        key=self.store.put(info,jpg(crop) if crop.size else b"",jpg(src))
        log.info("INTEL_PRIMARY review=%d status=%s face_px=%dx%d total_ms=%.1f",key,status,c-a,d-b,elapsed)
        if crop.size:
            self.recent.submit(info,crop)
            try: self.tasks.put_nowait((key,crop))
            except queue.Full: log.warning("Large diagnostic busy review=%s",key)
        if pair and -.1<=time.time()-ts<=1.5:
            name,cos,gap=pair
            return dict(type="face",model="intel_0095",confirmed=True,frames=2,
                        id=obj["id"],camera=self.camera,timestamp=ts,name=name,
                        score=float(cos),cos=float(cos),margin=float(gap),review=key)
