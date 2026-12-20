"""Run with KiCad's bundled Python (pcbnew). Compare actual copper lands to
independent TI drawing transcriptions; this does not qualify real assembly.
"""
from pathlib import Path
import json,hashlib
import pcbnew
r=Path(__file__).resolve().parents[1];h=r/'hardware/blocks/temperature_guard'
expected={
 'TI_DDC0006A':(2.7,1.1,6),
 'TI_DBV0006A':(2.6,1.1,6),
 'TI_DBV0005A':(2.6,1.1,5),
 'TI_DBZ0003A':(2.1,1.3,3)}
records=[]
for name,(row,width,count) in expected.items():
 left=-row/2;right=row/2
 want={'1':(left,-.95),'2':(left,0),'3':(left,.95),'4':(right,.95),'5':(right,-.95)}
 if count==6:want.update({'5':(right,0),'6':(right,-.95)})
 if count==3:want={'1':(left,-.95),'2':(left,.95),'3':(right,0)}
 for base in [h/'libraries/Hyottoko.pretty',r/'hardware/rev-c/libraries/Hyottoko.pretty']:
  f=pcbnew.FootprintLoad(str(base),name);assert f is not None,name
  pads={p.GetNumber():p for p in f.Pads()};assert set(pads)==set(want)
  for no,(x,y) in want.items():
   p=pads[no];at=p.GetPosition();size=p.GetSize()
   assert abs(pcbnew.ToMM(at.x)-x)<1e-6 and abs(pcbnew.ToMM(at.y)-y)<1e-6,(name,no)
   assert abs(pcbnew.ToMM(size.x)-width)<1e-6 and abs(pcbnew.ToMM(size.y)-.6)<1e-6
  records.append({'path':str((base/(name+'.kicad_mod')).relative_to(r)),'pads':len(pads),'sha256':hashlib.sha256((base/(name+'.kicad_mod')).read_bytes()).hexdigest()})
report={'status':'PASS','reader':'KiCad 10.0.7 pcbnew','manufacturer_patterns_checked':4,'library_copies_checked':2,'footprints':records,'scope':'Copper dimensions, pad numbering and native parser; no solder, stencil, 3D or complete mechanical qualification','design_ready':False}
(h/'reports/native-footprints.json').write_text(json.dumps(report,indent=2)+'\n')
print('Four TI patterns: native copper geometry/pins PASS in standalone and Rev C libraries')
