import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).parent/"frigate_custom/frigate/data_processing/common/face"))
from policy import Pair
from recent import Recent, filename
from unittest.mock import patch
import json
from journal import Store,serve

class Checks(unittest.TestCase):
    def test_pair(self):
        p=Pair()
        def step(t,rank=('example',.70,.35)):
            if p.accept_frame(t,t):
                return p.observe(t,t,rank,1,10)
        self.assertFalse(step(100))
        self.assertFalse(step(100))
        self.assertFalse(step(100.2,('other',.9,.45)))
        self.assertFalse(step(100.4,None))
        self.assertFalse(step(101.5))
        self.assertTrue(step(101.7))
        self.assertFalse(step(111.6))
        self.assertFalse(step(111.8))
        self.assertTrue(step(112))
        self.assertFalse(p.accept_frame(120,124))
        for bad in [(.69,.7),(.85,.34),(float('nan'),.5),(.7,float('inf'))]:
            p=Pair()
            self.assertFalse(step(100))
            self.assertFalse(step(100.5,('example',*bad)))
            self.assertFalse(p.first)

    def test_retry_after_confirmed_pair(self):
        for missed in (None, ('example',.699,.5), ('example',.82,.349)):
            with self.subTest(missed=missed):
                p=Pair()
                valid=('example',.70,.35)
                def probe(t,rank=valid):
                    self.assertTrue(p.accept_frame(t,t))
                    return p.observe(t,t,rank,1,10)
                self.assertIsNone(probe(100))
                self.assertEqual(probe(100.25),valid)
                self.assertFalse(p.accept_frame(110,110))
                self.assertIsNone(probe(110.25,missed))
                self.assertFalse(p.accept_frame(111,111))
                self.assertIsNone(probe(111.25,missed))
                self.assertIsNone(probe(112.25))
                self.assertIsNone(probe(112.5,missed))
                self.assertIsNone(probe(113.5))
                self.assertEqual(probe(113.75),valid)
                self.assertFalse(p.accept_frame(123.5,123.5))
                self.assertIsNone(probe(123.75))

    def test_recent_names(self):
        info=dict(event="123.4-ab12",status="rejected",name="candidate",cos=.67)
        parts=filename(info,125.5).split("-")
        self.assertEqual(parts,["123.4","ab12","125.500000","unknown","0.670000.webp"])
        info.update(status="first",cos=.76)
        self.assertIn("-unknown-",filename(info,125.6))
        info.update(status="pair",name="test-name")
        self.assertIn("-test_name-",filename(info,125.7))
        # Legacy entries written in the same clock tick must stay distinct.
        self.assertNotEqual(filename(dict(info,review_id=1),125.7),
                            filename(dict(info,review_id=2),125.7))
        info["event"]="../invalid"
        with self.assertRaises(ValueError):
            filename(info,125.7)

    @patch("recent.encode_webp",side_effect=lambda crop:crop)
    @patch("recent.decode_jpeg",side_effect=lambda data:data)
    def test_local_import(self,decode,encode):
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/"review.db")
            album=Path(d)/"person"
            album.mkdir()
            (album/"keep.webp").write_bytes(b"keep")
            for n in range(18):
                store.put(dict(camera="entry",event="123.4-ab12",status="rejected",
                               cos=.6,frame_time=1000+n),str(n).encode(),b"scene")
            store.put(dict(camera="other"),b"other",b"scene")
            store.put(dict(camera="entry"),b"",b"scene")
            off=Recent(d,0,"entry")
            self.assertEqual(off.import_latest(store),0)
            self.assertFalse(off.folder.exists())
            rec=Recent(d,15,"entry")
            rec.folder.mkdir()
            (rec.folder/"old.webp").write_bytes(b"old")
            server=serve(store,0,recent=rec)
            url="http://127.0.0.1:%s/recent"%server.server_port
            try:
                with self.assertRaises(HTTPError): urlopen(url,b"")
                request=Request(url,b"",{"X-Review":"1"})
                self.assertEqual(json.load(urlopen(request))["added"],15)
                self.assertEqual(rec.import_latest(store),0)
                self.assertEqual({p.read_bytes() for p in rec.folder.iterdir()},
                                 {str(n).encode() for n in range(3,18)})
                self.assertEqual(len(store.page(100)),20)
                self.assertEqual((album/"keep.webp").read_bytes(),b"keep")
                rec.submit(dict(camera="entry",event="123.4-ab12",frame_time=1020,
                                status="first",cos=.8),b"new")
                rec.pending.join()
                self.assertEqual(len(list(rec.folder.glob("*.webp"))),15)
                self.assertIn(b"new",[p.read_bytes() for p in rec.folder.iterdir()])
            finally:
                server.shutdown()
                server.server_close()

    def test_review(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/'db',limit=10)
            key=store.put({'name':'test'},b'face',b'scene')
            server=serve(store,0)
            url='http://127.0.0.1:%s/'%server.server_port
            try:
                self.assertIn(b'Corect',urlopen(url).read())
                self.assertEqual(urlopen(url+'face/1').read(),b'face')
                with self.assertRaises(HTTPError): urlopen(url+'vote/1/wrong',b'')
                for vote in ['wrong','correct','reset']:
                    urlopen(Request(url+'vote/1/'+vote,b'',{'X-Review':'1'})).close()
                    self.assertEqual(store.page(10)[0]['vote'],None if vote=='reset' else vote)
                store.put({},b'face',b'scene')
                self.assertIsNone(store.image(key,'face'))
                with store.db() as c: c.execute("UPDATE reviews SET ts=0")
                store.clean()
                self.assertEqual(store.page(10),[])
            finally:
                server.shutdown()
                server.server_close()
if __name__=='__main__': unittest.main()
