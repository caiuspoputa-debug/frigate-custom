import tempfile
from pathlib import Path
import unittest
from ruamel.yaml import YAML
from standalone import migrate,seed_faces,prepare

sample="""mqtt:
  enabled: true
  host: test-broker
  topic_prefix: example
cameras:
  entrance:
    ffmpeg:
      inputs:
        - path: rtsp://camera.local/main
          roles: [detect]
    detect:
      fps: 5
    snapshots:
      enabled: true
  garden:
    enabled: false
    ffmpeg:
      inputs:
        - path: rtsp://other.local/main
          roles: [detect]
"""

class Standalone(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            (d/"config.yml").write_text(sample)
            migrate(d,True,"entrance")
            get=lambda:YAML().load((d/"config.yml").read_text())
            self.assertFalse(get()["mqtt"]["enabled"])
            path=get()["database"]["path"]
            self.assertNotEqual(path,path.replace("frigate.db","backup.db"))
            self.assertNotEqual(path,"/config/frigate.db")
            self.assertEqual(list(get()["cameras"]),["entrance"])
            self.assertEqual(get()["face_recognition"]["custom_yunet_width"],640)
            self.assertEqual(get()["cameras"]["entrance"]["detect"]["fps"],5)
            self.assertFalse(get()["cameras"]["entrance"]["snapshots"]["enabled"])
            self.assertEqual((d/"original.yml").read_text(),sample)
            migrate(d,False,"entrance")
            self.assertEqual(get()["mqtt"]["topic_prefix"],"example")
            self.assertTrue(get()["cameras"]["entrance"]["snapshots"]["enabled"])
            self.assertNotIn("custom_min_cosine",get()["face_recognition"])
            self.assertIn("garden",get()["cameras"])
            migrate(d,True,"entrance")
            self.assertFalse(get()["mqtt"]["enabled"])
    def test_handover(self):
        import copy
        from standalone import handover
        data=YAML().load(sample)
        data["face_recognition"]={"enabled":True,"model_size":"large","recognition_threshold":.93}
        data["detectors"]={"object":{"type":"edgetpu","device":"usb"}}
        self.assertEqual(handover(copy.deepcopy(data),"entrance"),data)
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            YAML().dump(data,d/"original.yml")
            migrate(d,True,"entrance")
            migrate(d,False,"entrance","handover")
            self.assertEqual(YAML().load((d/"config.yml").read_text()),data)
            migrate(d,True,"entrance")
            self.assertFalse(YAML().load((d/"config.yml").read_text())["mqtt"]["enabled"])
        data["face_recognition"]["custom_model"]="intel"
        with self.assertRaises(ValueError):
            handover(data,"entrance")

    def test_gallery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("registered","train"):
                f=root/"in"/name/"face.jpg"
                f.parent.mkdir(parents=True)
                f.write_bytes(b"fixture")
            self.assertEqual(seed_faces(root/"in",root/"out"),1)
            self.assertEqual(seed_faces(root/"in",root/"out"),0)
            self.assertFalse((root/"out/train").exists())
    def test_bad_source(self):
        for camera in ("bad",""):
            with self.assertRaises(ValueError):
                prepare(YAML().load(sample),True,camera)
        with self.assertRaises(ValueError):
            prepare(YAML().load(sample.replace("camera.local","ccab4aaf-frigate")),True,"entrance")
if __name__=="__main__":
    unittest.main()
