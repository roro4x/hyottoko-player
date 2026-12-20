import Part, json
from pathlib import Path
s=Part.Shape();s.read("/Users/aldnsnk/Documents/dev/hyottoko-player/mechanical/components/SJ-3502-SMT-TR.step")
for i,p in enumerate(s.Solids):
 b=p.BoundBox
 print(i, b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax)
