"""Handle processing images for face detection and recognition."""

import base64
import datetime
import json
import logging
import os
import shutil
import resource
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from frigate.comms.embeddings_updater import EmbeddingsRequestEnum
from frigate.comms.event_metadata_updater import (
    EventMetadataPublisher,
    EventMetadataTypeEnum,
)
from frigate.comms.inter_process import InterProcessRequestor
from frigate.config import FrigateConfig
from frigate.const import FACE_DIR, MODEL_CACHE_DIR
from frigate.data_processing.common.face.model import (
    ArcFaceRecognizer,
    FaceNetRecognizer,
    FaceRecognizer,
)
from frigate.types import TrackedObjectUpdateTypesEnum
from frigate.util.builtin import EventsPerSecond, InferenceSpeed
from frigate.util.image import area
from frigate.util.path import safe_join, sanitize_path_component

from ..types import DataProcessorMetrics
from .api import RealTimeProcessorApi

logger = logging.getLogger(__name__)


MAX_DETECTION_HEIGHT = 1080
MAX_FACES_ATTEMPTS_AFTER_REC = 6
MAX_FACE_ATTEMPTS = 12


class FaceRealTimeProcessor(RealTimeProcessorApi):
    def __init__(
        self,
        config: FrigateConfig,
        requestor: InterProcessRequestor,
        sub_label_publisher: EventMetadataPublisher,
        metrics: DataProcessorMetrics,
    ):
        super().__init__(config, metrics)
        self.face_config = config.face_recognition
        self.requestor = requestor
        self.sub_label_publisher = sub_label_publisher
        self.face_detector: cv2.FaceDetectorYN | None = None
        self.requires_face_detection = "face" not in self.config.objects.all_objects
        self.person_face_history: dict[str, list[tuple[str, float, int]]] = {}
        self.camera_current_people: dict[str, list[str]] = {}
        self.probe_stats = {}
        self.last_face_probe: dict[str, float] = {}
        self.recognizer: FaceRecognizer
        self.faces_per_second = EventsPerSecond()
        self.inference_speed = InferenceSpeed(self.metrics.face_rec_speed)

        GITHUB_ENDPOINT = os.environ.get("GITHUB_ENDPOINT", "https://github.com")

        download_path = os.path.join(MODEL_CACHE_DIR, "facedet")
        self.model_files = {
            "facedet.onnx": f"{GITHUB_ENDPOINT}/NickM-27/facenet-onnx/releases/download/v1.0/facedet.onnx",
            "landmarkdet.yaml": f"{GITHUB_ENDPOINT}/NickM-27/facenet-onnx/releases/download/v1.0/landmarkdet.yaml",
        }

        if not all(
            os.path.exists(os.path.join(download_path, n))
            for n in self.model_files.keys()
        ):
            # conditionally import ModelDownloader
            from frigate.util.downloader import ModelDownloader

            self.downloader = ModelDownloader(
                model_name="facedet",
                download_path=download_path,
                file_names=list(self.model_files.keys()),
                download_func=self.__download_models,
                complete_func=self.__build_detector,
            )
            self.downloader.ensure_model_files()
        else:
            self.__build_detector()

        self.label_map: dict[int, str] = {}

        choice = self.face_config.custom_model
        if choice == "native":
            choice = self.face_config.model_size
        self.custom_extra = choice in ("intel", "sface")
        if self.custom_extra:
            from frigate.data_processing.common.face.recognizers import GalleryRecognizer
            self.recognizer = GalleryRecognizer(self.config)
        elif choice == "small":
            self.recognizer = FaceNetRecognizer(self.config)
        else:
            self.recognizer = ArcFaceRecognizer(self.config)

        if choice == "intel" and self.face_config.custom_full_retry:
            cv2.setNumThreads(2)
        logger.info("CUSTOM recognizer=%s width=%s recheck=%s", choice,
                    self.face_config.custom_yunet_width, self.face_config.custom_full_retry)
        self.recognizer.build()
        self.observer=None
        self.primary=None
        options=Path("/data/options.json")
        if options.is_file():
            settings=json.loads(options.read_text())
            if settings.get("mode")=="handover":
                if self.custom_extra:
                    raise ValueError("Handover requires a native recognizer")
                if settings.get("intel_primary") is True:
                    if choice!="large" or not self.requires_face_detection:
                        raise ValueError("Intel primary requires Large diagnostics and manual face detection")
                    from frigate.data_processing.common.face.primary import Primary
                    self.primary=Primary(settings["preview_camera"],self.config,self.recognizer)
                    return
                try:
                    from frigate.data_processing.common.face.observer import IntelObserver
                    self.observer=IntelObserver(settings["preview_camera"],self.config)
                except Exception as exc:
                    logger.error("INTEL_TEST initialization failed %s",type(exc).__name__)


    CONFIG_UPDATE_TOPIC = "config/face_recognition"

    def update_config(self, topic: str, payload: Any) -> None:
        """Update face recognition config at runtime."""
        if topic != self.CONFIG_UPDATE_TOPIC:
            return

        previous_min_area = self.config.face_recognition.min_area
        self.config.face_recognition = payload
        self.face_config = payload

        for camera_config in self.config.cameras.values():
            if camera_config.face_recognition.min_area == previous_min_area:
                camera_config.face_recognition.min_area = payload.min_area

        logger.debug("Face recognition config updated dynamically")

    def __download_models(self, path: str) -> None:
        try:
            file_name = os.path.basename(path)
            # conditionally import ModelDownloader
            from frigate.util.downloader import ModelDownloader

            ModelDownloader.download_from_url(self.model_files[file_name], path)
        except Exception as e:
            logger.error(f"Failed to download {path}: {e}")

    def __build_detector(self) -> None:
        self.face_detector = cv2.FaceDetectorYN.create(
            os.path.join(MODEL_CACHE_DIR, "facedet/facedet.onnx"),
            config="",
            input_size=(320, 320),
            score_threshold=0.5,
            nms_threshold=0.3,
        )
        self.faces_per_second.start()

    def __detect_face(
        self, input: np.ndarray, threshold: float
    ) -> tuple[int, int, int, int] | None:
        """Detect faces in input image."""
        if not self.face_detector:
            return None

        height,width=input.shape[:2]
        cap=self.face_config.custom_yunet_width
        ratio=min(1.,MAX_DETECTION_HEIGHT/height,cap/width if cap else 1.)
        if ratio<1:
            input=cv2.resize(input,(max(1,round(width*ratio)),max(1,round(height*ratio))),
                             interpolation=cv2.INTER_AREA)
        sx,sy=width/input.shape[1],height/input.shape[0]
        self.face_detector.setInputSize((input.shape[1], input.shape[0]))
        faces = self.face_detector.detect(input)

        if faces is None or faces[1] is None:
            return None  # type: ignore[unreachable]

        face = None

        for _, potential_face in enumerate(faces[1]):
            if potential_face[-1] < threshold:
                continue

            x,y,w,h=potential_face[:4]
            bbox=(max(0,int(x*sx)),max(0,int(y*sy)),
                  min(width,int(x*sx)+int(w*sx)),min(height,int(y*sy)+int(h*sy)))
            if bbox[2]<=bbox[0] or bbox[3]<=bbox[1]:
                continue
            if face is None or area(bbox)>area(face):
                face=bbox
                pts=potential_face[4:14].reshape(5,2)
                self.custom_points=np.float32(pts*[sx,sy]-bbox[:2])

        return face

    def __update_metrics(self, duration: float) -> None:
        self.faces_per_second.update()
        self.inference_speed.update(duration)

    def _retry_interval(self, obj: dict[str, Any]) -> int:
        if obj["camera"] not in self.face_config.retry_cameras:
            return 0
        return (self.face_config.retry_known_seconds if obj.get("sub_label")
                else self.face_config.retry_unknown_seconds)

    def needs_face_frame(self, obj: dict[str, Any]) -> bool:
        if self.primary is not None:
            return self.config.cameras[obj["camera"]].face_recognition.enabled and self.primary.needs(obj)
        # Video updates continue even if Frigate has no new event to publish.
        if (obj.get("label") != "person" or obj.get("false_positive")
                or obj.get("end_time") is not None
                or not self.config.cameras[obj["camera"]].face_recognition.enabled
                or (obj.get("sub_label") and obj["id"] not in self.person_face_history)):
            return False
        interval = self._retry_interval(obj)
        if not interval:
            return False
        now = time.monotonic()
        last = self.last_face_probe.setdefault(obj["id"], now)
        return now - last >= interval

    def process_frame(self, obj_data: dict[str, Any], frame: np.ndarray) -> None:
        """Look for faces in image."""
        self.metrics.face_rec_fps.value = self.faces_per_second.eps()
        camera = obj_data["camera"]

        if not self.config.cameras[camera].face_recognition.enabled:
            logger.debug(f"Face recognition disabled for camera {camera}, skipping")
            return

        start = datetime.datetime.now().timestamp()
        id = obj_data["id"]

        # don't run for non person objects
        if obj_data.get("label") != "person":
            logger.debug("Not processing face for a non person object.")
            return

        if self.primary is not None:
            try:
                decision=self.primary.inspect(obj_data,frame)
                if decision:
                    self.requestor.send_data("tracked_object_update",json.dumps(decision))
                    self.primary.store.update(decision["review"],"sent",1)
                    self.sub_label_publisher.publish((id,decision["name"],decision["score"]),
                                                     EventMetadataTypeEnum.sub_label.value)
            except Exception:
                self.primary.tracks.pop(id,None)
                logger.exception("INTEL_PRIMARY processing failed")
            return

        sample = time.monotonic_ns()
        if self.observer is not None:
            try:
                self.observer.offer(obj_data,frame,sample)
            except Exception as exc:
                logger.warning("INTEL_TEST submission failed %s",type(exc).__name__)

        # don't overwrite sub label for objects that have a sub label
        # that is not a face
        if obj_data.get("sub_label") and id not in self.person_face_history:
            logger.debug(
                f"Not processing face due to existing sub label: {obj_data.get('sub_label')}."
            )
            return

        # Preserve the fast initial sampling. After the original cap,
        # allow one probe per interval, even if a probe finds no usable face.
        limit = MAX_FACES_ATTEMPTS_AFTER_REC if obj_data.get("sub_label") else MAX_FACE_ATTEMPTS
        periodic = len(self.person_face_history.get(id, ())) >= limit
        if periodic and not self.needs_face_frame(obj_data):
            return
        if self._retry_interval(obj_data):
            self.last_face_probe[id] = time.monotonic()
        diagnostics = (self.face_config.retry_diagnostics
                       and camera in self.face_config.retry_cameras)
        if diagnostics:
            stats = self.probe_stats.setdefault(id, [0, 0, None, None])
            stats[0] += 1
            prev = stats[3]
            stats[3] = time.monotonic()
            logger.info("FACE_DIAG probe=%d periodic=%s gap_ms=%.0f",
                        stats[0], periodic, -1 if prev is None else 1000*(stats[3]-prev))
        if periodic:
            logger.debug("Periodic face retry for %s on %s", id, camera)

        native_start = time.monotonic()
        face: dict[str, Any] | None = None

        paired = (getattr(self,"custom_extra",False) and self.face_config.custom_full_retry
                  and self.requires_face_detection)
        if paired:
            from frigate.data_processing.common.face.recheck import resolve
            if not self.face_detector or not obj_data.get("box"):
                return
            started = time.monotonic()
            bgr = cv2.cvtColor(frame, cv2.COLOR_YUV2BGR_I420)
            height,width = bgr.shape[:2]
            left,top,right,bottom = obj_data["box"]
            cfg = self.face_config
            def probe(cap):
                view = bgr
                if cap:
                    view = cv2.resize(bgr,(cap,max(1,round(height*cap/width))),
                                      interpolation=cv2.INTER_AREA)
                h,w = view.shape[:2]
                self.face_detector.setInputSize((w,h))
                faces = self.face_detector.detect(view)[1]
                if faces is None:
                    return None
                candidates = []
                for item in faces:
                    if not np.isfinite(item).all() or item[-1] < cfg.detection_threshold:
                        continue
                    x,y,bw,bh = item[:4]*np.array([width/w,height/h]*2)
                    if not (left <= x+bw/2 < right and top <= y+bh/2 < bottom):
                        continue
                    x0,y0 = max(0,int(x)),max(0,int(y))
                    x1,y1 = min(width,x0+int(bw)),min(height,y0+int(bh))
                    if min(x1-x0,y1-y0)<16:
                        continue
                    if candidates:
                        return "ambiguous",None,None
                    pts = np.float32(item[4:14].reshape(5,2)*[width/w,height/h]-[x0,y0])
                    candidates.append(((x0,y0,x1,y1),pts))
                if not candidates:
                    return None
                box,pts = candidates[0]
                if area(box) < self.config.cameras[camera].face_recognition.min_area:
                    return None
                x0,y0,x1,y1 = box
                crop = bgr[y0:y1,x0:x1]
                return box,crop,self.recognizer.rank(crop,pts)

            minimum = cfg.custom_min_cosine
            if minimum is not None:
                minimum = max(minimum,cfg.recognition_threshold,cfg.unknown_score+1e-8)
            match,route = resolve(probe,cfg.custom_yunet_width,width,minimum,cfg.custom_min_margin)
            if diagnostics:
                logger.info("FACE_DIAG route=%s width=%d total_ms=%.1f",route,
                            cfg.custom_yunet_width,1000*(time.monotonic()-started))
                stats[1] += 1
            if match is None:
                self.__update_metrics(datetime.datetime.now().timestamp() - start)
                return
            _,face_frame,ranked = match
            res = ranked[:2]
        elif self.requires_face_detection:
            logger.debug("Running manual face detection.")
            person_box = obj_data.get("box")

            if not person_box:
                logger.debug(f"No person box available for {id}")
                return

            # YuNet (cv2.FaceDetectorYN) is trained on BGR
            bgr = cv2.cvtColor(frame, cv2.COLOR_YUV2BGR_I420)
            left, top, right, bottom = person_box
            person = bgr[top:bottom, left:right]
            face_box = self.__detect_face(person, self.face_config.detection_threshold)

            if not face_box:
                logger.debug("Detected no faces for person object.")
                return

            face_frame = person[
                max(0, face_box[1]) : min(frame.shape[0], face_box[3]),
                max(0, face_box[0]) : min(frame.shape[1], face_box[2]),
            ]

            # check that face is correct size
            if area(face_box) < self.config.cameras[camera].face_recognition.min_area:
                logger.debug(
                    f"Detected face that is smaller than the min_area {face} < {self.config.cameras[camera].face_recognition.min_area}"
                )
                return

        else:
            # don't run for object without attributes
            if not obj_data.get("current_attributes"):
                logger.debug("No attributes to parse.")
                return

            attributes: list[dict[str, Any]] = obj_data.get("current_attributes", [])
            for attr in attributes:
                if attr.get("label") != "face":
                    continue

                if face is None or attr.get("score", 0.0) > face.get("score", 0.0):
                    face = attr

            # no faces detected in this frame
            if not face:
                logger.debug(f"No face attributes found for {id}")
                return

            face_box = face.get("box")

            # check that face is valid
            if (
                not face_box
                or area(face_box)
                < self.config.cameras[camera].face_recognition.min_area
            ):
                logger.debug(f"Invalid face box {face}")
                return

            face_frame = cv2.cvtColor(frame, cv2.COLOR_YUV2BGR_I420)

            face_frame = face_frame[
                max(0, face_box[1]) : min(frame.shape[0], face_box[3]),
                max(0, face_box[0]) : min(frame.shape[1], face_box[2]),
            ]

        if face_frame.size == 0:
            logger.debug(f"Empty face crop for {id}")
            return

        if diagnostics:
            classify_start = time.monotonic()
        if not paired and getattr(self,"custom_extra",False):
            res = self.recognizer.classify(face_frame,
                self.custom_points if self.requires_face_detection else None)
        elif not paired:
            res = self.recognizer.classify(face_frame)
        if diagnostics and not paired:
            now = time.monotonic()
            stats[1] += 1
            usage = resource.getrusage(resource.RUSAGE_SELF)
            logger.info("FACE_DIAG classify_ms=%.1f locate_ms=%.1f raw_score=%.4f peak_rss_mib=%.1f cpu_seconds=%.2f",
                        1000*(now-classify_start), 1000*(classify_start-stats[3]),
                        float(res[1]) if res else -1, usage.ru_maxrss/1024,
                        usage.ru_utime+usage.ru_stime)

        if not res:
            logger.debug(f"Face recognizer returned no result for {id}")
            self.__update_metrics(datetime.datetime.now().timestamp() - start)
            return

        sub_label, score = res

        if score <= self.face_config.unknown_score:
            sub_label = "unknown"

        logger.debug(
            f"Detected best face for person as: {sub_label} with probability {score}"
        )

        if self.observer is not None and camera == self.observer.camera:
            h,w = face_frame.shape[:2]
            logger.info("NATIVE_TEST model=%s candidate=%r score=%.4f total_ms=%.1f "
                        "sample=%s face_px=%dx%d area_px2=%d frame_px=%dx%d",
                        self.face_config.model_size,sub_label,score,
                        1000*(time.monotonic()-native_start),sample,w,h,w*h,
                        frame.shape[1],frame.shape[0]*2//3)

        self.write_face_attempt(
            face_frame, id, datetime.datetime.now().timestamp(), sub_label, score
        )

        if id not in self.person_face_history:
            self.person_face_history[id] = []

            if camera not in self.camera_current_people:
                self.camera_current_people[camera] = []

            self.camera_current_people[camera].append(id)

        self.person_face_history[id].append(
            (sub_label, score, face_frame.shape[0] * face_frame.shape[1])
        )
        # Sliding window bounds memory and lets newer, clearer faces win.
        del self.person_face_history[id][:-MAX_FACE_ATTEMPTS]
        (weighted_sub_label, weighted_score) = self.weighted_average(
            self.person_face_history[id]
        )

        # A previous match must never substitute for current face evidence.
        if paired or camera in self.face_config.retry_cameras:
            if (not weighted_sub_label or sub_label == "unknown"
                    or sub_label != weighted_sub_label or not 0 < score <= 1):
                self.__update_metrics(datetime.datetime.now().timestamp() - start)
                return
            weighted_score = min(float(weighted_score), float(score))

        if diagnostics:
            elapsed = (time.monotonic()-stats[3])*1000
            if (stats[2] is None and weighted_score >= self.face_config.recognition_threshold
                    and obj_data.get("start_time") is not None):
                stats[2] = round(1000*(start-obj_data["start_time"])+elapsed)
            logger.info("FACE_DIAG accepted_score=%.4f processing_ms=%.1f first_threshold_ms=%s",
                        weighted_score, elapsed, stats[2])

        self.requestor.send_data(
            "tracked_object_update",
            json.dumps(
                {
                    "type": TrackedObjectUpdateTypesEnum.face,
                    "name": weighted_sub_label,
                    "score": weighted_score,
                    **({"model": self.face_config.custom_model,
                        "margin": float(ranked[2]), "cos": float(ranked[1]),
                        "route": route} if paired else {}),
                    "id": id,
                    "camera": camera,
                    "timestamp": start,
                }
            ),
        )

        existing = obj_data.get("sub_label")
        if isinstance(existing, (tuple, list)) and existing:
            existing = existing[0]
        if (weighted_score >= self.face_config.recognition_threshold
                and not (periodic and existing == weighted_sub_label)):
            self.sub_label_publisher.publish(
                (id, weighted_sub_label, weighted_score),
                EventMetadataTypeEnum.sub_label.value,
            )

        self.__update_metrics(datetime.datetime.now().timestamp() - start)

    def handle_request(
        self, topic: str, request_data: dict[str, Any]
    ) -> dict[str, Any] | None:
        if topic == EmbeddingsRequestEnum.clear_face_classifier.value:
            self.recognizer.clear()
            if self.primary is not None:
                self.primary.rebuild()
            return {"success": True, "message": "Face classifier cleared."}
        elif topic == EmbeddingsRequestEnum.recognize_face.value:
            img = cv2.imdecode(
                np.frombuffer(base64.b64decode(request_data["image"]), dtype=np.uint8),
                cv2.IMREAD_COLOR,
            )

            # detect faces with lower confidence since we expect the face
            # to be visible in uploaded images
            face_box = self.__detect_face(img, 0.5)

            if not face_box:
                return {"message": "No face was detected.", "success": False}

            face = img[face_box[1] : face_box[3], face_box[0] : face_box[2]]
            res = self.recognizer.classify(face)

            if not res:
                return {"success": False, "message": "No face was recognized."}

            sub_label, score = res

            if score <= self.face_config.unknown_score:
                sub_label = "unknown"

            return {"success": True, "score": score, "face_name": sub_label}
        elif topic == EmbeddingsRequestEnum.register_face.value:
            label = request_data["face_name"]

            if request_data.get("cropped"):
                thumbnail = request_data["image"]
            else:
                img = cv2.imdecode(
                    np.frombuffer(
                        base64.b64decode(request_data["image"]), dtype=np.uint8
                    ),
                    cv2.IMREAD_COLOR,
                )

                # detect faces with lower confidence since we expect the face
                # to be visible in uploaded images
                face_box = self.__detect_face(img, 0.5)

                if not face_box:
                    return {
                        "message": "No face was detected.",
                        "success": False,
                    }

                face = img[face_box[1] : face_box[3], face_box[0] : face_box[2]]
                _, thumbnail = cv2.imencode(
                    ".webp", face, [int(cv2.IMWRITE_WEBP_QUALITY), 100]
                )

            # write face to library
            sanitized_label = sanitize_path_component(label)
            folder = safe_join(FACE_DIR, label)

            if sanitized_label is None or folder is None:
                return {
                    "message": f"Invalid face name: {label}",
                    "success": False,
                }

            file = os.path.join(
                folder, f"{sanitized_label}_{datetime.datetime.now().timestamp()}.webp"
            )
            os.makedirs(folder, exist_ok=True)

            # save face image
            with open(file, "wb") as output:
                output.write(thumbnail.tobytes())

            self.recognizer.clear()
            if self.primary is not None:
                self.primary.rebuild()
            return {
                "message": "Successfully registered face.",
                "success": True,
            }
        elif topic == EmbeddingsRequestEnum.reprocess_face.value:
            current_file: str = request_data["image_file"]
            (id_time, id_rand, timestamp, _, _) = current_file.split("-")
            img = None
            id = f"{id_time}-{id_rand}"

            if current_file:
                img = cv2.imread(current_file)

            if img is None:
                return {  # type: ignore[unreachable]
                    "message": "Invalid image file.",
                    "success": False,
                }

            res = self.recognizer.classify(img)

            if not res:
                return {
                    "message": "Model is still training, please try again in a few moments.",
                    "success": False,
                }

            sub_label, score = res

            if score <= self.face_config.unknown_score:
                sub_label = "unknown"

            if "-" in sub_label:
                sub_label = sub_label.replace("-", "_")

            if self.config.face_recognition.save_attempts:
                # write face to library
                folder = os.path.join(FACE_DIR, "train")
                os.makedirs(folder, exist_ok=True)
                new_file = os.path.join(
                    folder, f"{id}-{timestamp}-{sub_label}-{score}.webp"
                )
                shutil.move(current_file, new_file)

            return {
                "message": f"Successfully reprocessed face. Result: {sub_label} (score: {score:.2f})",
                "success": True,
                "face_name": sub_label,
                "score": score,
            }

        return None

    def expire_object(self, object_id: str, camera: str) -> None:
        if self.primary is not None:
            self.primary.tracks.pop(object_id,None)
        stats = self.probe_stats.pop(object_id, None)
        if stats:
            logger.info("FACE_DIAG end probes=%d classifications=%d first_threshold_ms=%s", *stats[:3])
        self.last_face_probe.pop(object_id, None)
        if object_id in self.person_face_history:
            self.person_face_history.pop(object_id)

            if object_id in self.camera_current_people.get(camera, []):
                self.camera_current_people[camera].remove(object_id)

    def weighted_average(
        self, results_list: list[tuple[str, float, int]], max_weight: int = 4000
    ) -> tuple[str | None, float]:
        """
        Calculates a robust weighted average, capping the area weight and giving more weight to higher scores.

        Args:
            results_list: A list of tuples, where each tuple contains (name, score, face_area).
            max_weight: The maximum weight to apply based on face area.

        Returns:
            A tuple containing the prominent name and its weighted average score, or (None, 0.0) if the list is empty.
        """
        if not results_list:
            return None, 0.0

        counts: dict[str, int] = {}
        weighted_scores: dict[str, float] = {}
        total_weights: dict[str, float] = {}

        for name, score, face_area in results_list:
            if name == "unknown":
                continue

            if name not in weighted_scores:
                counts[name] = 0
                weighted_scores[name] = 0.0
                total_weights[name] = 0.0

            # increase count
            counts[name] += 1

            # Capped weight based on face area
            weight: float = min(face_area, max_weight)

            # Score-based weighting (higher scores get more weight)
            weight *= (score - self.face_config.unknown_score) * 10
            weighted_scores[name] += score * weight
            total_weights[name] += weight

        if not weighted_scores:
            return None, 0.0

        best_name = max(weighted_scores, key=lambda k: weighted_scores[k])

        # If the number of faces for this person < min_faces, we are not confident it is a correct result
        if counts[best_name] < self.face_config.min_faces:
            return None, 0.0

        # If the best name has the same number of results as another name, we are not confident it is a correct result
        for name, count in counts.items():
            if name != best_name and counts[best_name] == count:
                return None, 0.0

        weighted_average = weighted_scores[best_name] / total_weights[best_name]

        return best_name, weighted_average

    def write_face_attempt(
        self,
        frame: np.ndarray,
        event_id: str,
        timestamp: float,
        sub_label: str,
        score: float,
    ) -> None:
        if self.config.face_recognition.save_attempts:
            # write face to library
            folder = os.path.join(FACE_DIR, "train")

            if "-" in sub_label:
                sub_label = sub_label.replace("-", "_")

            file = os.path.join(
                folder, f"{event_id}-{timestamp}-{sub_label}-{score}.webp"
            )
            os.makedirs(folder, exist_ok=True)
            cv2.imwrite(file, frame)

            files = sorted(
                filter(lambda f: f.endswith(".webp"), os.listdir(folder)),
                key=lambda f: os.path.getctime(os.path.join(folder, f)),
                reverse=True,
            )

            # delete oldest face image if maximum is reached
            if len(files) > self.config.face_recognition.save_attempts:
                Path(os.path.join(folder, files[-1])).unlink(missing_ok=True)
