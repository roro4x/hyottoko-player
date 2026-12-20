"""Inspect genuine Same Sky STEP; no tolerance or full-case fit claim."""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'docs/research/sources/jack25-screen-2026-10-22/sj1-2533.step'
OUT=ROOT/'mechanical/jack25-screen';OUT.mkdir(exist_ok=True)
shape=Part.Shape();shape.read(str(SRC))
assert shape.isValid() and len(shape.Solids)>0
def bounds(s):
 b=s.BoundBox
 return dict(min=[b.XMin,b.YMin,b.ZMin],max=[b.XMax,b.YMax,b.ZMax],size=[b.XLength,b.YLength,b.ZLength])
doc=App.newDocument('Jack25Screen');obj=doc.addObject('PartDesign::Feature','OfficialJackSTEP');obj.Shape=shape
doc.recompute();doc.saveAs(str(OUT/'sj1-2533-inspection.FCStd'))
report=dict(status='OFFICIAL_STEP_INSPECTED',case_fit_qualified=False,
 module='SJ1-2533-SMT-TR',whole=bounds(shape),solids=[bounds(s) for s in shape.Solids],
 source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),
 limits=['Nominal vendor geometry only; drawing tolerances and full PCB/case stack not applied',
         'Do not mistake nominal body height for whole connector including front barrel/pegs'])
(OUT/'step-inspection.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
