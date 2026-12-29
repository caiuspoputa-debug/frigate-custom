"""Build the standalone overlay from the tested shared recognition implementation."""
from pathlib import Path
import shutil
root = Path(__file__).parent
src, dst = root/"frigate_retry", root/"frigate_custom"
for lic in ("LICENSE-addons","LICENSE-frigate"):
    shutil.copyfile(src/lic,dst/lic)
for path in (src/"frigate").rglob("*.py"):
    rel=path.relative_to(src)
    if path.name=="mqtt.py":
        text=path.read_text(encoding="utf8").replace("if self.enabled:",'if self.enabled and not self._active():').replace(
            'Local diagnostic build requires mqtt.enabled=false','Preview requires mqtt.enabled=false')
        text+="""
    @staticmethod
    def _active():
        import json
        from pathlib import Path
        try:
            return json.loads(Path("/data/options.json").read_text()).get("mode") in ("active","handover")
        except (OSError,ValueError,TypeError,AttributeError):
            return False
"""
        (dst/rel).parent.mkdir(parents=True,exist_ok=True)
        (dst/rel).write_text(text,encoding="utf8")
        continue
    s=path.read_text(encoding="utf8")
    if path.name=="model.py":
        s=s[:s.index("def lab_gallery():")]+s[s.index("class ArcFaceRecognizer"):]
        for _ in range(2):
            a=s.index("            if self.config.face_recognition.lab_read_gallery:")
            s=s[:a]+s[s.index("            idx = 0",a):]
        s=s.replace("                if name == \"train\":",'                if name == "train" or name.startswith(".") or os.path.islink(os.path.join(dir,name)):')
        s=s.replace('                    img = cv2.imread(os.path.join(face_folder, image))','''                    if os.path.islink(os.path.join(face_folder,image)):
                        continue
                    img = cv2.imread(os.path.join(face_folder, image))''')
        s=s.replace('                    img = self.align_face(img, img.shape[1], img.shape[0])\n                    emb = self.face_embedder([img])[0].squeeze()', '''                    try:
                        img = self.align_face(img, img.shape[1], img.shape[0])
                        emb = self.face_embedder([img])[0].squeeze()
                        if not np.isfinite(emb).all():
                            continue
                    except (ValueError,cv2.error):
                        logger.warning("CUSTOM skipped unusable face")
                        continue''')
        s=s.replace('            self.model_builder_queue.put(face_embeddings_map)','''            logger.info("CUSTOM local gallery identities=%d samples=%d",
                        sum(bool(v) for v in face_embeddings_map.values()),sum(map(len,face_embeddings_map.values())))
            self.model_builder_queue.put(face_embeddings_map)''')
    if path.name=="classification.py":
        s=s.replace("    lab_read_gallery: bool = Field(default=False, strict=True)\n","")
    if path.name=="face.py":
        s=s.replace('        if paired:\n            pass\n        elif getattr(self,"lab_extra",False):','        if not paired and getattr(self,"lab_extra",False):')
        s=s.replace('        else:\n            res = self.recognizer.classify(face_frame)','        elif not paired:\n            res = self.recognizer.classify(face_frame)')
        s=s.replace('                    "score": weighted_score,','''                    "score": weighted_score,
                    **({"model": self.face_config.lab_model,
                        "margin": float(ranked[2]), "cos": float(ranked[1]),
                        "route": route} if paired else {}),''')
        s=s.replace('        self.recognizer.build()\n','''        if choice == "intel" and self.face_config.lab_full_retry:
            cv2.setNumThreads(2)
        logger.info("CUSTOM recognizer=%s width=%s recheck=%s", choice,
                    self.face_config.lab_yunet_width, self.face_config.lab_full_retry)
        self.recognizer.build()
''',1)
        s=s.replace('        self.recognizer.build()',"""        self.recognizer.build()
        self.observer=None
        options=Path("/data/options.json")
        if options.is_file():
            settings=json.loads(options.read_text())
            if settings.get("mode")=="handover":
                if self.lab_extra:
                    raise ValueError("Handover requires a native recognizer")
                try:
                    from frigate.data_processing.common.face.observer import IntelObserver
                    self.observer=IntelObserver(settings["preview_camera"],self.config)
                except Exception as exc:
                    logger.error("INTEL_TEST initialization failed %s",type(exc).__name__)
""",1)
        s=s.replace("        # don't overwrite sub label", """        sample = time.monotonic_ns()
        if self.observer is not None:
            try:
                self.observer.offer(obj_data,frame,sample)
            except Exception as exc:
                logger.warning("INTEL_TEST submission failed %s",type(exc).__name__)

        # don't overwrite sub label""",1)
        s=s.replace("        face: dict[str, Any] | None = None\n\n        paired", """        native_start = time.monotonic()
        face: dict[str, Any] | None = None

        paired""",1)
        s=s.replace("        self.write_face_attempt(\n", """        if self.observer is not None and camera == self.observer.camera:
            h,w = face_frame.shape[:2]
            logger.info("NATIVE_TEST model=%s candidate=%r score=%.4f total_ms=%.1f "
                        "sample=%s face_px=%dx%d area_px2=%d frame_px=%dx%d",
                        self.face_config.model_size,sub_label,score,
                        1000*(time.monotonic()-native_start),sample,w,h,w*h,
                        frame.shape[1],frame.shape[0]*2//3)

        self.write_face_attempt(
""",1)
    target=dst/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(s,encoding="utf8")
