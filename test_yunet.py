import ast
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from time import perf_counter as clock
src=ast.parse(Path("frigate_multi/multi.py").read_text())
for node in src.body:
    if getattr(node,"name","") in ("unit","locate","bench","overlap") or (isinstance(node,ast.Assign) and ast.unparse(node).startswith("profiles =")):
        exec(ast.unparse(node))
cv2=Mock()
cv2.resize.side_effect=lambda img,size,**kw:np.zeros((size[1],size[0],3))
img=np.zeros((720,1280,3))
det=Mock()
def detect(v):
    scale=v.shape[1]/1280
    return None,np.array([[100,100,30,40]+[110]*10+[1]],dtype=np.float32)*scale
det.detect.side_effect=detect
def embed(j,c,p):
    assert j==3 and c.shape[:2]==(40,30) and np.allclose(p,10)
    return [1,0]
for seq in range(4):
    row=bench(img,det,embed,np.eye(2),['A','B'],seq)
    assert all(v["iou"]==1 and v["candidate"]=="A" for v in row.values())
det.detect.side_effect=lambda img:(None,None)
assert all(v["box"] is None for v in bench(img,det,embed,None,None,1).values())
print("OK: 4 rotations, original crop and landmarks, missing faces")
