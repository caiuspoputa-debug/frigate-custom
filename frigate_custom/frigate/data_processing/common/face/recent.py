"""Local Frigate Recent Recognitions. Only the unassigned train directory is writable."""
import json
import logging
import os
from pathlib import Path
import queue
import re
import tempfile
import threading

log = logging.getLogger(__name__)


def filename(info, ts):
    # FaceLibrary.tsx expects event time, event suffix, frame time, label, score.
    event = info["event"]
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?-[a-zA-Z0-9_]+", event):
        raise ValueError("Invalid event ID")
    name = info.get("name") if info["status"] == "pair" else None
    if not name or not re.fullmatch(r"[\w .-]{1,60}", name):
        name = "unknown"
    score = max(0., min(float(info["cos"]), 1.))
    stamp = f"{ts:.6f}"
    if "frame_time" not in info and "review_id" in info:
        # Legacy journal timestamps may coincide. Keep the native numeric field.
        stamp += str(info["review_id"])
    return f"{event}-{stamp}-{name.replace('-', '_')}-{score:.6f}.webp"


def encode_webp(crop):
    import cv2
    ok, buf = cv2.imencode(".webp", crop)
    if not ok:
        raise ValueError("WebP encoding failed")
    return buf.tobytes()


def decode_jpeg(data):
    import cv2
    import numpy as np
    crop = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if crop is None:
        raise ValueError("Invalid journal crop")
    return crop


class Recent:
    def __init__(self, root, limit, camera):
        self.folder = Path(root) / "train"
        self.limit = limit
        self.camera = camera
        self.lock = threading.Lock()
        self.pending = queue.Queue(maxsize=16)
        if limit:
            threading.Thread(target=self.worker, daemon=True).start()

    def submit(self, info, crop):
        if not self.limit:
            return
        try:
            self.pending.put_nowait((info, crop))
        except queue.Full:
            log.warning("INTEL_RECENT busy, skipped one crop")

    def worker(self):
        while True:
            info, crop = self.pending.get()
            try:
                self.write(info, info["frame_time"], crop)
            except Exception:
                log.exception("INTEL_RECENT failed to save crop")
            finally:
                self.pending.task_done()

    def write(self, info, ts, crop):
        if not self.limit or info["camera"] != self.camera:
            return False
        target = self.folder / filename(info, ts)
        with self.lock:
            if self.folder.is_symlink():
                raise ValueError("Invalid train folder")
            self.folder.mkdir(parents=True, exist_ok=True)
            if target.exists():
                return False
            data = encode_webp(crop)
            with tempfile.NamedTemporaryFile(dir=self.folder, delete=False) as tmp:
                temp = Path(tmp.name)
            try:
                temp.write_bytes(data)
                temp.chmod(0o644)
                os.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)
            # Ignore a concurrent move by the manual assignment UI.
            files = []
            for entry in self.folder.glob("*.webp"):
                try:
                    if not entry.is_symlink() and entry.is_file():
                        files.append((entry.stat().st_mtime_ns, entry))
                except FileNotFoundError:
                    continue
            for _, old in sorted(files)[:-self.limit]:
                old.unlink(missing_ok=True)
            return True

    def import_latest(self, store):
        # Explicit user request only. Never replay the journal at startup.
        count = 0
        if self.limit:
            with store.db() as db:
                rows = db.execute(
                    "SELECT id,ts,info,face FROM reviews WHERE length(face)>0 "
                    "AND json_extract(info,'$.camera')=? ORDER BY id DESC LIMIT ?",
                    (self.camera, min(15, self.limit)),
                ).fetchall()
            for key, ts, raw, data in reversed(rows):
                info = json.loads(raw)
                info["review_id"] = key
                count += self.write(info, info.get("frame_time", ts), decode_jpeg(data))
        return count
