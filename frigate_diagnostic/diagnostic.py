import os, time, requests, hashlib, json, gc, signal
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace as NS
import re
tz = timezone.utc
options = json.loads(Path('/data/options.json').read_text())
cam = options['camera']
host = options['frigate_host']
if not re.fullmatch('[a-zA-Z0-9_-]+', cam) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9.-]*', host):
    raise ValueError('Use only a camera key and a hostname without URL, port or credentials')
duration = int(options['duration_minutes'])
active_interval = options['active_interval_ms'] / 1000
idle = options['idle_seconds']
if not (1 <= duration <= 1440 and 0.5 <= active_interval <= 60 and (1 <= idle <= 600)):
    raise ValueError('Invalid sampling options')
os.nice(10)
url = f'http://{host}:5000/api/'
session = requests.Session()
session.trust_env = False

def get(path, params):
    r = session.get(url + path, params=params, timeout=(2, 4), allow_redirects=False)
    if r.status_code != 200:
        raise RuntimeError('HTTP ' + str(r.status_code))
    return r

def active():
    rows = get('events', dict(cameras=cam, labels='person', in_progress=1, include_thumbnails=0, limit=5)).json()
    return any((x.get('camera') == cam and x.get('label') == 'person' and (x.get('end_time') is None) for x in rows))

def image():
    r = get(cam + '/latest.jpg', dict(quality=94))
    if r.headers.get('X-Frigate-Offline') == 'true':
        raise RuntimeError('offline')
    if not r.headers.get('content-type', '').startswith('image/'):
        raise RuntimeError('not image')
    img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError('jpeg')
    return (img, hashlib.sha256(r.content).digest())
import cv2, numpy as np
cv2.setNumThreads(1)
print('LIVE start', datetime.now(tz).isoformat(), 'minutes', duration)
probe, sig = image()
print('LIVE stream', probe.shape, 'active', active())
del probe
from frigate.config import FaceRecognitionConfig
from frigate.const import FACE_DIR, MODEL_CACHE_DIR
cache = Path(MODEL_CACHE_DIR) / 'facedet'
cache.mkdir(parents=True, exist_ok=True)
assets = {'facedet.onnx': 100416, 'landmarkdet.yaml': 56375857, 'arcface.onnx': 260694151, 'facenet.tflite': 93941044}
for name, size in assets.items():
    dest = cache / name
    if dest.is_file() and dest.stat().st_size == size:
        continue
    print('LIVE downloading', name)
    tmp = dest.with_suffix('.partial')
    source = 'https://github.com/NickM-27/facenet-onnx/releases/download/v1.0/' + name
    with session.get(source, stream=True, timeout=(15, 90)) as response:
        if response.status_code != 200:
            raise RuntimeError(f'Model download failed HTTP {response.status_code}')
        with tmp.open('wb') as fd:
            for chunk in response.iter_content(1048576):
                fd.write(chunk)
                if fd.tell() > size:
                    raise RuntimeError('Unexpected model length')
    if tmp.stat().st_size != size:
        raise RuntimeError('Incomplete model')
    tmp.replace(dest)
import frigate.embeddings
from frigate.data_processing.common.face.model import ArcFaceRecognizer, build_class_mean, similarity_to_confidence
from frigate.embeddings.onnx.face_embedding import FaceNetEmbedding
from concurrent.futures import ThreadPoolExecutor
clock = time.perf_counter
rec = ArcFaceRecognizer(NS(face_recognition=FaceRecognitionConfig(enabled=True, model_size='large', device='GPU')))
models = [FaceNetEmbedding(), rec.face_embedder]
root = Path(FACE_DIR)
groups = []
for folder in sorted(root.iterdir()):
    if folder.is_symlink() or not folder.is_dir() or folder.name.startswith('.') or (folder.name == 'train'):
        continue
    files = [p for p in sorted(folder.iterdir()) if not p.is_symlink() and p.is_file() and (p.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp'])]
    if files:
        groups.append(files)
print('LIVE gallery', len(groups), 'files', sum(map(len, groups)))
means = [[], []]
count = 0
for files in groups:
    both = [[], []]
    for p in files:
        try:
            if p.stat().st_size > 10000000:
                continue
            img = cv2.imdecode(np.frombuffer(p.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            if img is None or min(img.shape[:2]) < 16 or max(img.shape[:2]) > 2048:
                continue
            x = rec.align_face(img, img.shape[1], img.shape[0])
            pair = [m([x])[0].reshape(-1).copy() for m in models]
            if not all((np.isfinite(v).all() for v in pair)):
                continue
            for j in range(2):
                both[j].append(pair[j])
            count += 1
            if count % 30 == 0:
                print('LIVE gallery processed', count)
            time.sleep(0.1)
        except Exception as e:
            print('LIVE gallery skip', type(e).__name__)
    if both[0]:
        for j in range(2):
            means[j].append(build_class_mean(both[j]))
if not means[0]:
    raise RuntimeError('empty gallery')
print('LIVE models ready', count, len(means[0]))
gc.collect()
det = cv2.FaceDetectorYN.create(str(cache / 'facedet.onnx'), '', (320, 320), 0.5, 0.3)

def classify(j, x, blur):
    start = clock()
    v = models[j]([x])[0].reshape(-1)
    scores = [similarity_to_confidence(float(np.dot(v, m) / (np.linalg.norm(v) * np.linalg.norm(m) + 1e-12)), median=0.5 if j == 0 else 0.3) for m in means[j]]
    top = int(np.argmax(scores))
    return (top, max(0.0, round(float(scores[top]) - blur, 2)), round((clock() - start) * 1000, 1))

def faces(img):
    h, w = img.shape[:2]
    scale = min(1.0, 1080 / h)
    view = cv2.resize(img, (int(w * scale), int(h * scale))) if scale < 1 else img
    det.setInputSize((view.shape[1], view.shape[0]))
    boxes = det.detect(view)[1]
    if boxes is None:
        return []
    results = []
    for b in sorted(boxes, key=lambda b: -b[2] * b[3]):
        if b[-1] < 0.7 or b[2] * b[3] < 750 * scale * scale:
            continue
        x, y, a, d = [int(v / scale) for v in b[:4]]
        cut = img[max(0, y):min(h, y + d), max(0, x):min(w, x + a)]
        if cut.size and min(cut.shape[:2]) >= 16:
            results.append(cut)
    return results[:2]
deadline = time.time() + duration * 60
out = Path('/config') / datetime.now(tz).strftime('comparison-%Y%m%dT%H%M%SZ.json')
samples = out.with_suffix('.jsonl')
data = {'camera': cam, 'start': datetime.now(tz).isoformat(), 'hourly': {}, 'errors': 0, 'pairs': 0, 'frames': 0, 'polls': 0}

def add(b, k):
    b[k] = b.get(k, 0) + 1

def save(status):
    data.update(status=status, updated=datetime.now(tz).isoformat())
    tmp = out.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(out)
    print('LIVE', status, data['updated'], 'polls', data['polls'], 'frames', data['frames'], 'pairs', data['pairs'], 'errors', data['errors'])
pool = ThreadPoolExecutor(2)
next_idle = 0
last = 0
prev = None
running = True
fail = 0

def stop(*args):
    global running
    running = False
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
save('READY')
while running and time.time() < deadline:
    start = clock()
    try:
        now = datetime.now(tz)
        b = data['hourly'].setdefault(now.strftime('%Y-%m-%dT%H'), {})
        person = active()
        add(data, 'polls')
        if person:
            add(b, 'person_polls')
        if person or start >= next_idle:
            img, key = image()
            if key != prev:
                prev = key
                add(data, 'frames')
                add(b, 'frames')
                if data['frames'] <= 2:
                    print('LIVE fresh frame', img.shape, 'person', person)
                for crop in faces(img):
                    blur = rec.get_blur_confidence_reduction(crop)
                    aligned = rec.align_face(crop, crop.shape[1], crop.shape[0])
                    futures = [pool.submit(classify, j, aligned, blur) for j in (0, 1)]
                    s, l = [f.result() for f in futures]
                    light = round(float(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).mean()))
                    mono = bool(cv2.absdiff(crop[:, :, 0], crop[:, :, 2]).mean() < 5)
                    row = dict(at=now.isoformat(timespec='seconds'), brightness=light, low_chroma=mono, person_event=person, small=s[1], large=l[1], small_ms=s[2], large_ms=l[2], same_candidate=s[0] == l[0])
                    for c in (0.9, 0.95):
                        mode = ('agree' if s[0] == l[0] else 'conflict') if min(s[1], l[1]) >= c else 'small_only' if s[1] >= c else 'large_only' if l[1] >= c else 'neither'
                        k = 'at' + str(round(c * 100))
                        row[k] = mode
                        add(b, k + '_' + mode)
                    with samples.open('a') as fd:
                        fd.write(json.dumps(row) + '\n')
                    add(data, 'pairs')
                    add(b, 'pairs')
                    print('LIVE pair', now.strftime('%H:%M:%S'), row['at95'], s[1:], l[1:], light, mono)
            next_idle = start + idle
        fail = 0
    except Exception as e:
        fail += 1
        add(data, 'errors')
        if fail == 1 or fail % 30 == 0:
            print('LIVE issue', type(e).__name__)
    if start - last >= 60 or not last:
        save('ACTIVE' if not fail else 'RETRY')
        last = start
    time.sleep(max(0, min(deadline - time.time(), max(0.35, (min(15, 2 * fail) if fail else active_interval) - (clock() - start)))))
pool.shutdown()
save('FINISHED' if time.time() >= deadline else 'STOPPED')
