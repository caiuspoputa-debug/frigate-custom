import runpy
from unittest.mock import Mock
from pathlib import Path
import unittest

resolve = runpy.run_path(str(Path(__file__).parent/"frigate_custom/frigate/data_processing/common/face/recheck.py"))["resolve"]
def item(name="A", score=.68, margin=.35, x=0):
    return ((x,0,x+40,50),None,(name,score,margin))

class TestRecheck(unittest.TestCase):
    def check(self,first,full,expected,width=1280,minimum=.5,margin=.2):
        probe=Mock(side_effect=[first,full])
        match,route=resolve(probe,640,width,minimum,margin)
        self.assertEqual(route,expected)
        self.assertEqual(match is not None,expected in ("full","fast","native"))
        self.assertEqual([x.args[0] for x in probe.call_args_list],
                         [0] if width<=640 else [640] if expected in ("fast","ambiguous") else [640,0])
    def test_strong(self): self.check(item(),None,"fast")
    def test_small(self): self.check(item(),None,"native",width=640)
    def test_missed(self): self.check(None,item(),"full")
    def test_low(self): self.check(item(score=.3),item(),"full")
    def test_margin(self): self.check(item(margin=.1),item(),"full")
    def test_both_weak(self): self.check(item(score=.3),item(margin=.1),"full_rejected")
    def test_different(self): self.check(item(score=.3),item("B"),"conflict")
    def test_overlap(self): self.check(item(score=.2),item(x=50),"conflict")
    def test_ambiguous(self): self.check(("ambiguous",None,None),None,"ambiguous")
    def test_unset(self): self.check(item(),item(),"full_rejected",minimum=None)
    def test_uncalibrated(self): self.check(item(),item(),"full_rejected",margin=None)
    def test_no_gallery(self): self.check(((0,0,40,50),None,None),None,"full_rejected")
    def test_nonfinite(self): self.check(None,item(score=float("nan")),"full_rejected")

if __name__=="__main__":
    unittest.main()
