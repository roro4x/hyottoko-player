"""Inspect the TraceParts-named STEP supplied by the independent KiCad demo."""
import FreeCAD as App,Part,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'mechanical/components/usb4500-reference/USB4500-03-0-A_REVA.step'
print('READING_USB4500_STEP',flush=True)
s=Part.read(str(p));b=s.BoundBox
def box(shape):
 b=shape.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
r={'valid':s.isValid(),'solids':len(s.Solids),'bbox_raw_mm':box(s),'volume_mm3':s.Volume,
 'solid_bounds_raw_mm':[box(a) for a in s.Solids],
 'scope':'Raw source geometry inspection only, not aligned or qualified',
 'source_sha256':{str(a.relative_to(ROOT)):hashlib.sha256(a.read_bytes()).hexdigest() for a in [Path(__file__),p]}}
r['candidate_mounting_faces']=[]
for i,face in enumerate(s.Faces):
 b=face.BoundBox
 if isinstance(face.Surface,Part.Plane):
  c=face.CenterOfMass;n=face.normalAt(0,0)
  if (abs(n.y)>.99 and -.15<c.y<.15) or b.XMin>5.7 or b.XMax< -4.7:
   r['candidate_mounting_faces'].append({'index':i,'center_mm':[c.x,c.y,c.z],
    'normal':[n.x,n.y,n.z],'bbox':box(face),'area_mm2':face.Area})
assert r['valid'] and r['solids']>0
(ROOT/'mechanical/reports/usb4500-step-inspection.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:r[k] for k in ['valid','solids','bbox_raw_mm','volume_mm3']}),flush=True)
