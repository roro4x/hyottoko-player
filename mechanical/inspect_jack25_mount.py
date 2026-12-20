"""Recover mounting-face evidence from the nominal vendor STEP."""
from pathlib import Path
import json
import Part
ROOT=Path(__file__).resolve().parents[1]
shape=Part.Shape();shape.read(str(ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'))
rows=[]
for i,f in enumerate(shape.Faces):
 b=f.BoundBox
 if b.YLength<1e-6:
  rows.append(dict(face=i,y=b.YMin,area=f.Area,x=[b.XMin,b.XMax],z=[b.ZMin,b.ZMax]))
rows.sort(key=lambda f:f['y'])
print([name for name in dir(shape) if 'bound' in name.lower()])
(ROOT/'mechanical/jack25-screen/mounting-faces.json').write_text(json.dumps(rows,indent=2)+'\n')
print(json.dumps(rows,indent=2))
