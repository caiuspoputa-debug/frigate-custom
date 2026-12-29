import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).parent/"frigate_custom/frigate/data_processing/common/face"))
from policy import Pair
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
