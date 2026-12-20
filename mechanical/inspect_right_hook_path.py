"""Locate actual interference solids in failed saved assembly path poses."""
from pathlib import Path
import json
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/right-hook-study'
r=json.loads((OUT/'right-hook-check.json').read_text());doc=App.openDocument(str(OUT/'right-hook-study.FCStd'))
moving=Part.makeCompound([doc.getObject(n).Shape for n in r['moving_with_lid']])
rows=[]
for phase in dict.fromkeys(p['phase'] for p in r['sampled_assembly_path']):
 failures=[p for p in r['sampled_assembly_conflicts'] if p['phase']==phase]
 if not failures:continue
 p=failures[len(failures)//2];s=moving.copy()
 s.rotate(App.Vector(85.2,0,2.75),App.Vector(0,1,0),p['angle_deg'])
 s.translate(App.Vector(p['shift_x_mm'],0,p['lift_z_mm']))
 for hit in p['conflicts']:
  common=s.common(doc.getObject(hit['object']).Shape)
  boxes=[]
  for solid in common.Solids:
   b=solid.BoundBox;boxes.append({'volume_mm3':solid.Volume,'bbox_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]})
  rows.append({'phase':phase,'pose':p,'interference_solids':boxes})
(OUT/'interference-locations.json').write_text(json.dumps(rows,indent=2)+'\n')
print(json.dumps(rows,indent=2))
