"""Verify the actual exported coupon board; connector solid is unavailable."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/hirose-study'
step=OUT/'native-custom-board.step';shape=Part.read(str(step));assert shape.isValid() and len(shape.Solids)==1
box=shape.BoundBox;profile=ROOT/'hardware/stackup-study/stackup.json';stack=json.loads(profile.read_text())
body_h=sum(l['thickness_mm'] for l in stack['layers'] if l['name'] not in ['F.Cu','B.Cu','F.Mask','B.Mask'])
assert abs(box.XLength-16)<1e-6 and abs(box.YLength-9)<1e-6 and abs(box.ZLength-body_h)<1e-6
z=(box.ZMin+box.ZMax)/2
probes=[('rear PCB',20,-15,True),('side PCB',14,-20,True),('connector cutout',20,-20,False)]
for x in [14.6,25.4]:
 for y in [-16.77,-20]:probes.append(('plated slot',x,y,False))
for name,x,y,expected in probes:assert shape.isInside(App.Vector(x,y,z),1e-7,True)==expected,(name,x,y)
doc=App.newDocument('CX90MCouponBoard');obj=doc.addObject('PartDesign::Feature','Board');obj.Label='Native PCB only - no connector fit claim';obj.Shape=shape;doc.recompute();target=OUT/'native-custom-board.FCStd';doc.saveAs(str(target))
paths=[Path(__file__),step,OUT/'edge-0.2-shell-1.0/cx90m-coupon.kicad_pcb',profile]
r={'status':'NATIVE_COUPON_BOARD_STEP_PASS','design_ready':False,'connector_model_included':False,'connector_collision_qualified':False,
 'solids':len(shape.Solids),'valid':True,'bbox_mm':[box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax],
 'dielectric_body_height_mm':box.ZLength,'includes_outer_copper_or_mask':False,'point_probes_checked':len(probes),'volume_mm3':shape.Volume,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'fcstd_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
(OUT/'native-step-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'solids':r['solids'],'point_probes':len(probes),'connector_model_included':False}))
