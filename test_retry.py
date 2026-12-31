"""Run from the directory above frigate_custom with Python 3.11+, PyYAML and Pydantic 2."""
import ast, datetime, json, logging, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock
import yaml
from pydantic import BaseModel, ConfigDict, ValidationError
root=Path(__file__).parent/'frigate_custom'
class FrigateBaseModel(BaseModel):
    model_config=ConfigDict(extra='forbid',protected_namespaces=())
exec((root/'frigate/config/classification.py').read_text(encoding='utf8').replace('from .base import FrigateBaseModel',''))
def extract(path,name,methods):
    tree=ast.parse((root/'frigate'/path).read_text(encoding='utf8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==name)
    cls.bases=[]
    cls.body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
    assert len(cls.body)==len(methods)
    exec('from __future__ import annotations\n'+ast.unparse(cls),globals())
    for n in tree.body:
        if isinstance(n,ast.Assign) and ast.unparse(n).startswith('MAX_'):
            exec(ast.unparse(n),globals())
extract('data_processing/real_time/face.py','FaceRealTimeProcessor',{'_retry_interval','needs_face_frame','process_frame','weighted_average','expire_object'})
extract('embeddings/maintainer.py','EmbeddingMaintainer',{'_process_frame_updates'})
time=NS(monotonic_ns=lambda:1,monotonic=lambda:time.now)
logger=logging.getLogger('test')
TrackedObjectUpdateTypesEnum=NS(face='face')
EventMetadataTypeEnum=NS(sub_label=NS(value='sub_label'))
CameraTypeEnum=NS(lpr='lpr')
CustomStateClassificationProcessor=type('Custom',(),{})
class Frame:
    size=30000
    shape=(100,100,3)
    def __getitem__(self,key): return self
cv2=NS(cvtColor=lambda f,c:f,COLOR_YUV2BGR_I420=0)
area=lambda b:(b[2]-b[0])*(b[3]-b[1])
class Retry(unittest.TestCase):
    def setUp(self):
        time.now=0
        self.f=f=FaceRealTimeProcessor()
        f.face_config=FaceRecognitionConfig(enabled=True,retry_cameras=["cam"],retry_unknown_seconds=10,retry_known_seconds=60)
        cam=NS(face_recognition=NS(enabled=True,min_area=750),type='generic',frame_shape_yuv=())
        f.config=NS(cameras={'cam':cam},classification=NS(custom={}))
        f.primary=None
        f.observer=None
        f.metrics=Mock()
        f.faces_per_second=Mock()
        f.last_face_probe={}
        f.probe_stats={}
        f.person_face_history={}
        f.camera_current_people={}
        f.requires_face_detection=False
        f.recognizer=Mock()
        f.recognizer.classify.return_value=('Ana',0.4)
        f.requestor=Mock()
        f.sub_label_publisher=Mock()
        f.write_face_attempt=Mock()
        f._FaceRealTimeProcessor__update_metrics=Mock()
        self.o=dict(id='a',camera='cam',label='person',stationary=True,current_attributes=[dict(label='face',box=[0,0,100,100])])
        self.m=m=EmbeddingMaintainer()
        m.config=f.config
        m.realtime_processors=[f]
        m.frame_manager=Mock()
        m.frame_manager.get.return_value=Frame()
        m.detection_subscriber=Mock()
        m.detection_subscriber.check_for_update.return_value=('video',('cam','frame',0,[self.o],[],[]))
    def probe(self,n):
        for _ in range(n): self.f.process_frame(self.o,Frame())
    def video(self,t):
        time.now=t
        self.m._process_frame_updates()
    def test_limit_then_known(self):
        f=self.f
        self.probe(20)
        self.assertEqual(f.recognizer.classify.call_count,12)
        f.recognizer.classify.return_value=('Ana',0.99)
        self.video(9.99)
        self.m.frame_manager.get.assert_not_called()
        self.video(10)
        self.probe(1)
        self.assertEqual(f.recognizer.classify.call_count,13)
        self.assertEqual(f.sub_label_publisher.publish.call_args.args[0][:2],('a','Ana'))
        self.o['sub_label']=('Ana',0.99)
        self.video(69.99)
        self.assertEqual(f.recognizer.classify.call_count,13)
        self.video(70)
        self.assertEqual(f.recognizer.classify.call_count,14)
        f.sub_label_publisher.publish.assert_called_once()
        self.assertEqual(len(f.person_face_history['a']),12)
    def test_known_six(self):
        self.probe(1)
        self.o['sub_label']=('Ana',0.99)
        self.probe(10)
        self.assertEqual(self.f.recognizer.classify.call_count,6)
    def test_stationary_no_face(self):
        attrs=self.o.pop('current_attributes')
        self.video(0)
        self.video(10)
        self.assertFalse(self.f.person_face_history)
        self.o['current_attributes']=attrs
        self.video(19)
        self.f.recognizer.classify.assert_not_called()
        self.video(20)
        self.f.recognizer.classify.assert_called_once()
        self.m.frame_manager.close.assert_called_with('frame')
    def test_expire(self):
        self.probe(12)
        self.f.expire_object('a','cam')
        self.assertFalse(self.f.last_face_probe or self.f.person_face_history or self.f.camera_current_people['cam'])
    def test_disable(self):
        self.f.face_config.retry_unknown_seconds=0
        self.probe(15)
        self.video(600)
        self.probe(1)
        self.assertEqual(self.f.recognizer.classify.call_count,12)
        self.f.face_config.retry_known_seconds=0
        self.o['sub_label']=('Ana',0.99)
        self.video(900)
        self.probe(1)
        self.assertEqual(self.f.recognizer.classify.call_count,12)
    def test_filters(self):
        for change in [dict(false_positive=True),dict(end_time=12),dict(label='dog'),dict(sub_label='other')]:
            self.assertFalse(self.f.needs_face_frame(self.o|change))
        self.f.config.cameras['cam'].face_recognition.enabled=False
        self.video(0)
        self.video(12)
        self.m.frame_manager.get.assert_not_called()
    def test_missing_frame(self):
        self.probe(12)
        self.m.frame_manager.get.side_effect=FileNotFoundError
        self.video(11)
        self.f.recognizer.classify.assert_called()
        self.assertEqual(self.f.recognizer.classify.call_count,12)
    def test_other_camera(self):
        self.f.face_config.retry_cameras=["elsewhere"]
        self.probe(15)
        self.video(100)
        self.assertEqual(self.f.recognizer.classify.call_count,12)
    def test_fresh_score(self):
        self.f.recognizer.classify.return_value=("Ana",0.99)
        self.probe(6)
        self.o["sub_label"]=("Ana",0.99)
        self.f.requestor.reset_mock()
        self.f.recognizer.classify.return_value=("Ana",0.4)
        self.video(60)
        self.f.requestor.send_data.assert_not_called()
        self.f.recognizer.classify.return_value=("Ana",0.89)
        self.video(120)
        self.assertLessEqual(json.loads(self.f.requestor.send_data.call_args.args[1])["score"],0.89)
    def test_opt_in(self):
        self.f.face_config=FaceRecognitionConfig(enabled=True)
        self.assertFalse(self.f.needs_face_frame(self.o))
        self.assertFalse(self.f.face_config.arcface_openvino_cpu)
    def test_mqtt_blocked(self):
        ns=dict(FrigateBaseModel=FrigateBaseModel,EnvString=str,FREQUENCY_STATS_POINTS=30)
        src=(root/"frigate/config/mqtt.py").read_text(encoding="utf8")
        exec("\n".join(line for line in src.splitlines() if not line.startswith(("from frigate","from ."))),ns)
        self.assertFalse(ns["MqttConfig"](enabled=False).enabled)
        with self.assertRaisesRegex(ValidationError,"Preview requires"):
            ns["MqttConfig"](enabled=True,host="localhost")
    def test_diagnostics(self):
        global resource
        resource=Mock()
        resource.getrusage.return_value=NS(ru_maxrss=1024,ru_utime=1,ru_stime=1)
        self.f.face_config.retry_diagnostics=True
        self.f.recognizer.classify.return_value=("Ana",0.99)
        self.o["start_time"]=datetime.datetime.now().timestamp()
        with self.assertLogs("test",level="INFO") as logs:
            self.probe(1)
            self.f.expire_object("a","cam")
        lines=str(logs.output)
        self.assertIn("classify_ms",lines)
        self.assertIn("end probes=1 classifications=1",lines)
        self.assertNotIn("Ana",lines)
        self.assertFalse(self.f.probe_stats)
    def test_schema(self):
        for k in ['retry_known_seconds','retry_unknown_seconds']:
            for x in [-1,86401,True,'10',1.5]:
                with self.assertRaises(ValidationError): FaceRecognitionConfig(**{k:x})
            for x in [0,1,86400]: FaceRecognitionConfig(**{k:x})
        manifest=yaml.safe_load((root/'config.yaml').read_text())
        self.assertEqual(manifest['image'],'ghcr.io/caiuspoputa-debug/frigate-custom')
        self.assertEqual(manifest['slug'],'frigate_custom')
        self.assertEqual(manifest['arch'],['amd64'])
        self.assertRegex(manifest['version'],r'^\d+\.\d+\.\d+-\d+$')
        self.assertEqual(manifest['boot'],'manual')
if __name__=='__main__': unittest.main(verbosity=2)

