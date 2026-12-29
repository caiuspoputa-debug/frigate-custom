"""Read-only, sequential face benchmark. No control channel or image exports."""
import os
import gc
import threading
import queue
import re
import sys
import time
import json
import signal
import hashlib
import statistics
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace
import requests
import numpy as np
import cv2
import openvino as ov

cv2.setNumThreads(1)
clock = time.perf_counter
base = "https://github.com/NickM-27/facenet-onnx/releases/download/v1.0/"
intel = "https://storage.openvinotoolkit.org/repositories/open_model_zoo/2023.0/models_bin/1/face-reidentification-retail-0095/FP32/face-reidentification-retail-0095."
models = {
    "facedet.onnx": (base+"facedet.onnx", "321aa5a6afabf7ecc46a3d06bfab2b579dc96eb5c3be7edd365fa04502ad9294"),
    "landmarkdet.yaml": (base+"landmarkdet.yaml", "70dd8b1657c42d1595d6bd13d97d932877b3bed54a95d3c4733a0f740d1fd66b"),
    "arcface.onnx": (base+"arcface.onnx", "ec639a0429b4819130d1405a2d3b38beaa4cc4a6c5bd9cf48b94fdf65461de83"),
    "facenet.tflite": (base+"facenet.tflite", "54660297ebad23b7106a8ccd05f2f2f616b3d39bf7d7e82e148cf8ed7e27ae1a"),
    "sface.onnx": ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx","0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
    "intel.xml": (intel+"xml","d5adadadf98f45459bf740b0d5cb425b029ef81133280d3b4f9d0ba0d565b8e21b834c3d030448b8926d849340a8ca7a"),
    "intel.bin": (intel+"bin","953bb75f16d4e7faa0a19700871e6107726cb83e0e062215a841848335694a1e274c61efacab81b4d240d935fe30efda"),
}
names = ["small", "large", "sface", "intel"]
source_api = "http://ccc84268-frigate-custom:5000/api/"
session = requests.Session()
session.trust_env = False
stop = False


def fetch(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, (source, expected) in models.items():
        dest = cache/name
        def valid(p):
            h = hashlib.sha256() if len(expected)==64 else hashlib.sha384()
            with p.open("rb") as f:
                for block in iter(lambda: f.read(1048576), b""):
                    h.update(block)
            return h.hexdigest() == expected
        if dest.is_file() and valid(dest):
            continue
        print("MULTI download", name)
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


def initialize(cache):
    import frigate.embeddings
    from frigate.config import FaceRecognitionConfig
    from frigate.data_processing.common.face.model import ArcFaceRecognizer
    from frigate.embeddings.onnx.face_embedding import FaceNetEmbedding
    core = ov.Core()
    def compile_cpu(file, shape=None):
        net = core.read_model(str(cache/file))
        if shape:
            net.reshape(shape)
        return core.compile_model(net, "CPU", {"PERFORMANCE_HINT":"LATENCY",
            "INFERENCE_PRECISION_HINT":"f32","INFERENCE_NUM_THREADS":2})
    # Use Frigate's own alignment and preprocessing for the two native models.
    from frigate.embeddings.onnx.face_embedding import ArcfaceEmbedding
    class Runner:
        def get_input_names(self):
            return ["data"]
        def run(self, inputs):
            return [arc([np.ascontiguousarray(inputs["data"])])[0].copy()]
    arc = compile_cpu("arcface.onnx", [1,3,112,112])
    ir = compile_cpu("intel.xml")
    class LocalEmbedding(ArcfaceEmbedding):
        def _load_model_and_utils(self):
            self.runner = Runner()
    from frigate.data_processing.common.face import model as face
    face.ArcfaceEmbedding = LocalEmbedding
    rec = ArcFaceRecognizer(SimpleNamespace(face_recognition=FaceRecognitionConfig(enabled=True,model_size="large")))
    small = FaceNetEmbedding()
    sf = cv2.FaceRecognizerSF.create(str(cache/"sface.onnx"),"")
    yn = cv2.FaceDetectorYN.create(str(cache/"facedet.onnx"),"", (320,320),.7,.3)

    def embed(j, img, points=None):
        h,w = img.shape[:2]
        if j < 2:
            aligned = rec.align_face(img,w,h)
            return (small if j==0 else rec.face_embedder)([aligned])[0].reshape(-1).copy()
        if points is None:
            gray = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
            ok, landmarks = rec.landmark_detector.fit(gray,np.array([(0,0,w,h)]))
            if not ok:
                raise ValueError("No landmarks")
            p = landmarks[0][0]
            points = np.float32([p[36:42].mean(0),p[42:48].mean(0),p[30],p[48],p[54]])
        aligned = target(img,points,j==3)
        if j==2:
            return sf.feature(aligned).reshape(-1).copy()
        return ir([cv2.dnn.blobFromImage(aligned)])[0].reshape(-1).copy()
    return rec, yn, embed


def gallery(root, embed, indices=range(4)):
    from frigate.data_processing.common.face.model import build_class_mean
    labels = []
    refs = [[] for _ in indices]
    samples = skipped = 0
    for folder in sorted(root.iterdir()):
        if folder.is_symlink() or not folder.is_dir() or folder.name.startswith(".") or folder.name=="train":
            continue
        batch = [[] for _ in names]
        for p in sorted(folder.iterdir()):
            if stop:
                raise SystemExit
            if p.is_symlink() or not p.is_file() or p.suffix.lower() not in (".webp",".png",".jpg",".jpeg"):
                continue
            try:
                if p.stat().st_size>10000000:
                    raise ValueError()
                img=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
                if img is None or min(img.shape[:2])<16 or max(img.shape[:2])>2048:
                    raise ValueError()
                vectors=[embed(j,img) for j in indices]
                for v in vectors:
                    unit(v)
            except Exception as e:
                skipped += 1
                print("MULTI skipped",type(e).__name__)
                if skipped>=5 and not samples:
                    raise RuntimeError("Gallery initialization failed") from None
                continue
            for b,v in zip(batch,vectors):
                b.append(v)
            samples += 1
            if samples%20==0:
                print("MULTI gallery",samples)
            time.sleep(.25)
        if batch[0]:
            labels.append(folder.name)
            for r,b in zip(refs,batch):
                r.append(unit(build_class_mean(b)))
    if len(refs[0])<2:
        raise RuntimeError("Need at least two enrolled identities")
    print("MULTI GALLERY",len(refs[0]),"samples",samples,"skipped",skipped)
    return [np.stack(r) for r in refs], labels


def get(path,params):
    r=session.get(source_api+path,params=params,timeout=(2,5),allow_redirects=False)
    if r.status_code!=200 or r.headers.get("X-Frigate-Offline")=="true":
        raise RuntimeError("Custom HTTP/offline "+str(r.status_code))
    return r


def frame(camera):
    r=get(camera+"/latest.jpg",dict(quality=95))
    img=cv2.imdecode(np.frombuffer(r.content,np.uint8),cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Frame decode")
    return img,hashlib.sha256(r.content).digest()


def locate(img,det,width=0):
    h,w=img.shape[:2]
    view=img
    if width and width<w:
        view=cv2.resize(img,(width,round(h*width/w)),interpolation=cv2.INTER_AREA)
    vh,vw=view.shape[:2]
    det.setInputSize((vw,vh))
    boxes=det.detect(view)[1]
    if boxes is None:
        return
    boxes=boxes.copy()
    boxes[:,:14:2]*=w/vw
    boxes[:,1:14:2]*=h/vh
    for b in sorted(boxes,key=lambda b:-b[2]*b[3]):
        if b[2]*b[3]<750:
            continue
        x,y,bw,bh=map(int,b[:4])
        x0,y0=max(0,x),max(0,y)
        crop=img[y0:min(h,y+bh),x0:min(w,x+bw)]
        if min(crop.shape[:2])>=16:
            return (x0,y0,crop.shape[1],crop.shape[0]),crop,np.float32(b[4:14].reshape(5,2)-[x0,y0])


def cut(img,det):
    found=locate(img,det)
    return found[1:] if found else None


profiles=[("base",0,1),("parallel",0,2),("w896",896,2),("w640",640,2)]


def overlap(a,b):
    x,y,w,h=a
    u,v,p,q=b
    i=max(0,min(x+w,u+p)-max(x,u))*max(0,min(y+h,v+q)-max(y,v))
    return i/(w*h+p*q-i)


def bench(img,det,embed,refs,labels,seq):
    row={}
    for i in range(len(profiles)):
        name,width,threads=profiles[(i+seq)%len(profiles)]
        cv2.setNumThreads(threads)
        start=clock()
        found=locate(img,det,width)
        split=clock()
        item={"detect_ms":round((split-start)*1000,1),"box":None}
        row[name]=item
        if not found:
            continue
        box,crop,points=found
        sims=refs@unit(embed(3,crop,points))
        top=int(sims.argmax())
        margin=float(sims[top]-np.partition(sims,-2)[-2])
        end=clock()
        item.update(box=box,candidate=labels[top],cos=round(float(sims[top]),5),
                    margin=round(margin,5),ms=round((end-split)*1000,1),
                    total_ms=round((end-start)*1000,1))
    base_box=row["base"]["box"]
    for entry in row.values():
        if base_box and entry["box"]:
            entry["iou"]=round(overlap(base_box,entry["box"]),4)
    return row


def compare(crop, points, rec, embed, refs, labels, sequence, detect_ms):
    from frigate.data_processing.common.face.model import similarity_to_confidence
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    row={"at":stamp(),"w":crop.shape[1],"h":crop.shape[0],"area":crop.shape[0]*crop.shape[1],
         "light":round(float(gray.mean()),1),"sharpness":round(cv2.Laplacian(gray,cv2.CV_64F).var(),1),
         "detect_ms":round(detect_ms,1)}
    picks=[]
    for k in range(4):
        j=(sequence+k)%4
        start=clock()
        v=unit(embed(j,crop,points))
        sims=refs[j]@v
        top=int(sims.argmax())
        picks.append(top)
        first=float(sims[top])
        second=float(np.partition(sims,-2)[-2])
        result={"candidate":labels[top],"cos":round(first,5),"margin":round(first-second,5)}
        if j<2:
            blur=rec.get_blur_confidence_reduction(crop)
            result["score"]=max(0.,round(float(similarity_to_confidence(first,median=.5 if j==0 else .3))-blur,2))
        ms=(clock()-start)*1000
        result.update(ms=round(ms,1),total_ms=round(ms+detect_ms,1))
        row[names[j]]=result
    row["same_top"]=len(set(picks))==1
    return row


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sample_frames(camera, interval, deadline, pending, stats, done):
    due=clock()
    previous=last=None
    while not stop and due<deadline:
        if done.wait(max(0,due-clock())) or stop or clock()>=deadline:
            break
        started=clock()
        at=stamp()
        if last is not None:
            stats["gap_ms"]=round((started-last)*1000)
        last=started
        stats["polls"]+=1
        try:
            img,key=frame(camera)
            item=(img,at,key==previous,stats["polls"])
            previous=key
            try:
                pending.get_nowait()
                stats["dropped"]+=1
            except queue.Empty:
                pass
            pending.put_nowait(item)
        except Exception as exc:
            stats["fetch_errors"]+=1
            print("MULTI fetch issue",type(exc).__name__)
        due+=interval
        while due<clock() and due<deadline:
            stats["missed"]+=1
            due+=interval


def run():
    from frigate.const import FACE_DIR, MODEL_CACHE_DIR
    cache=Path(MODEL_CACHE_DIR)/"facedet"
    smoke="--smoke" in sys.argv
    if not smoke:
        opt=json.loads(Path("/data/options.json").read_text())
        cam=opt["camera"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",cam) or cam=="camera_test":
            raise ValueError("Set camera in app options")
        print("MULTI source Custom Autonomous",frame(cam)[0].shape)
    fetch(cache)
    rec,det,embed=initialize(cache)
    test=np.random.default_rng(42).integers(0,255,(128,128,3),dtype=np.uint8)
    vectors=[unit(embed(j,test)) for j in range(4)]
    print("MULTI warmup", [len(v) for v in vectors])
    if smoke:
        refs=[np.stack([v,-v]) for v in vectors]
        row=compare(test,None,rec,embed,refs,["ref0","ref1"],1,1.0)
        assert all(row[m]["candidate"]=="ref0" for m in names)
        assert row["same_top"] and all(row[m]["cos"]>.99 for m in names)
        assert len(bench(test,det,embed,refs[3],["a","b"],0))==4
        print("SMOKE OK")
        return
    fast=opt.get("benchmark","yunet_intel")=="yunet_intel"
    refs,labels=gallery(Path(FACE_DIR),embed,[3] if fast else range(4))
    if fast:
        print("MULTI YuNet Intel 0095",profiles)
        bench(test,det,embed,refs[0],labels,0)
    gc.collect()
    out=Path("/config")/datetime.now(timezone.utc).strftime("multi-%Y%m%dT%H%M%SZ.json")
    data=dict(frames=0,faces=0,errors=0,start=stamp(),models=names)
    keys=[p[0] for p in profiles] if fast else names
    data["models"]=["intel"] if fast else names
    totals={m:[] for m in keys}
    if fast:
        data["profiles"]={m:dict(hits=0,miss=0,extra=0,other_box=0,disagree=0) for m in keys}
    def report(status):
        data.update(updated=stamp(),status=status)
        for m,v in totals.items():
            if v:
                data[m]={"median_total_ms":round(statistics.median(v),1),"p90_total_ms":round(float(np.percentile(v,90)),1),"under200":sum(t<200 for t in v)}
        tmp=out.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2))
        tmp.replace(out)
        print("MULTI",status,data["updated"],"interval",interval,"frames",data["frames"],
              "faces",data["faces"],"errors",data["errors"]+data["fetch_errors"],
              "gap_ms",data["gap_ms"],"dropped",data["dropped"],"missed",data["missed"])
    interval=opt["active_seconds"]
    data.update(interval_seconds=interval,polls=0,gap_ms=None,dropped=0,missed=0,fetch_errors=0)
    pending=queue.Queue(maxsize=1)
    done=threading.Event()
    deadline=clock()+opt["duration_minutes"]*60
    worker=threading.Thread(target=sample_frames,args=(cam,interval,deadline,pending,data,done),daemon=True)
    Path("/tmp/multi-ready").touch()
    report("READY")
    last=clock()
    worker.start()
    try:
        while not stop and (worker.is_alive() or not pending.empty()):
            if clock()-last>=15:
                report("ACTIVE")
                last=clock()
            try:
                img,at,duplicate,poll=pending.get(timeout=.5)
            except queue.Empty:
                continue
            try:
                data["frames"]+=1
                if fast:
                    row=bench(img,det,embed,refs[0],labels,poll)
                    has_face=any(r["box"] for r in row.values())
                    if has_face and not duplicate:
                        data["faces"]+=1
                        b=row["base"]
                        for m,r in row.items():
                            stats=data["profiles"][m]
                            if not b["box"]:
                                stats["extra"]+=int(bool(r["box"]))
                            elif not r["box"]:
                                stats["miss"]+=1
                            elif r["iou"]<.5:
                                stats["other_box"]+=1
                            else:
                                stats["hits"]+=1
                                stats["disagree"]+=int(r["candidate"]!=b["candidate"])
                                totals[m].append(r["total_ms"])
                    row.update(capture_request=at,duplicate=duplicate,poll=poll)
                    with out.with_suffix(".jsonl").open("a") as f:
                        f.write(json.dumps(row)+"\n")
                    if has_face:
                        print("YUNET sample",json.dumps(row,separators=(",",":")))
                    if poll%5==1:
                        print("YUNET detect_ms",*[m+"="+str(row[m]["detect_ms"]) for m in keys])
                    continue
                t=clock()
                found=cut(img,det)
                if found:
                    row=compare(*found,rec,embed,refs,labels,data["faces"],(clock()-t)*1000)
                    row.update(capture_request=at,duplicate=duplicate,poll=poll)
                    with out.with_suffix(".jsonl").open("a") as f:
                        f.write(json.dumps(row)+"\n")
                    data["faces"]+=1
                    for m in names:
                        totals[m].append(row[m]["total_ms"])
                    print("MULTI sample",json.dumps(row,separators=(",",":")))
            except Exception as exc:
                data["errors"]+=1
                print("MULTI issue",type(exc).__name__)
    finally:
        done.set()
        worker.join(timeout=8)
    report("STOPPED" if stop else "FINISHED")


def halt(*args):
    global stop
    stop=True


if __name__=="__main__":
    os.nice(12)
    signal.signal(signal.SIGTERM,halt)
    signal.signal(signal.SIGINT,halt)
    run()
