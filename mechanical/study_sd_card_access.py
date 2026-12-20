"""Conditional card access coupon with reference panels, not a complete case."""
import FreeCAD as App,Part,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/sd-card-access-study';OUT.mkdir(parents=True,exist_ok=True)
access_path=ROOT/'hardware/layout-study/sd-card-access-check.json'
z_path=ROOT/'hardware/reports/bluetooth-mechanical-budget.json'
access=json.loads(access_path.read_text());z=json.loads(z_path.read_text())
assert access['status']=='INSERTED_CARD_REFERENCE_AND_TOP_ACCESS_PASS'
for name,want in access['source_sha256'].items():
 p=Path(name) if Path(name).is_absolute() else ROOT/name
 assert hashlib.sha256(p.read_bytes()).hexdigest()==want,name
doc=App.newDocument('SDCardAccessConditionalStudy')
def feature(name,shape,label):
 obj=doc.addObject('Part::Feature',name);obj.Label=label;obj.Shape=shape
 assert shape.isValid() and len(shape.Solids)==1;return obj
def box(bounds):
 x,y,zz,X,Y,Z=bounds;return Part.makeBox(X-x,Y-y,Z-zz,App.Vector(x,y,zz))
panel=z['printed_panel_assumption_mm_each'];height=z['external_target_mm'][2]
bottom=feature('BottomReferencePanel',box([0,0,0,86,54.7,panel]),'REFERENCE bottom panel0.4mm; stiffness/tolerances unqualified')
top=feature('TopReferencePanel',box([0,0,height-panel,86,54.7,height]),'REFERENCE top panel0.4mm; not a finished enclosure')
slot=next(o for o in z['objects'] if o['part']=='DM3D-SF microSD socket')
x,y,X,Y=access['inserted_card_reserved_bbox_xy_mm'];lower=slot['bottom'];upper=slot['top']
card_bounds=[x,y,lower,X,Y,upper]
card=feature('InsertedCardAccessEnvelope',box(card_bounds),'INSERTED CARD ACCESS ENVELOPE; assumed full socket Z, not exact card')
travel=access['withdrawal_scenario_mm']
sweep_bounds=[x-travel,y,lower,X,Y,upper]
sweep=feature('WithdrawalSweptEnvelope',box(sweep_bounds),'20mm straight withdrawal scenario; not hand/finger clearance')
# A single reference side wall with a functional opening. Full frame, joins,
# corners, fastening and printing capabilities are deliberately not implied.
port_allowance=.2;wall_thickness=.4
opening_bounds=[-.1,y-port_allowance,lower-port_allowance,wall_thickness+.1,Y+port_allowance,upper+port_allowance]
wall_shape=box([0,0,panel,wall_thickness,54.7,height-panel]).cut(box(opening_bounds))
wall=feature('LeftWallWithDraftPort',wall_shape,'REFERENCE sidewall with draft SD port; not a qualified printable part')
checks=[]
for envelope in [card,sweep]:
 for other in [top,bottom,wall]:
  volume=envelope.Shape.common(other.Shape).Volume
  assert volume<1e-8,(envelope.Name,other.Name,volume)
  checks.append({'a':envelope.Name,'b':other.Name,'intersection_mm3':volume})
doc.recompute();doc.saveAs(str(OUT/'sd-card-access.FCStd'))
objects=[bottom,top,wall,card,sweep]
step=OUT/'sd-card-access.step';Part.makeCompound([o.Shape for o in objects]).exportStep(str(step))
again=Part.read(str(step));assert again.isValid() and len(again.Solids)==5
paths=[Path(__file__),access_path,z_path]
report={'status':'CONDITIONAL_CARD_ACCESS_REFERENCE_COUPON_PASS','design_ready':False,
 'complete_enclosure':False,'reference_panel_thickness_mm':panel,'reference_sidewall_thickness_mm':wall_thickness,
 'card_access_envelope_bbox_xyz_mm':card_bounds,'withdrawal_sweep_bbox_xyz_mm':sweep_bounds,
 'draft_port_cut_bbox_xyz_mm':opening_bounds,'port_margin_mm_each':port_allowance,
 'port_vertical_and_card_tolerance_qualified':False,'conditional_intersections':checks,
 'step_reload_solids':len(again.Solids),'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),
 'limits':['Card XY includes assumed0.2mm reserve, not vendor maxima','Card/access Z conservatively uses whole socket envelope; actual card mating plane unqualified',
 'No complete frame/fastening/corners/printed supports/pushers/battery/PCB/component maximum-body assembly',
 'Reference sidewall opening proves only conditional coupon clearance, not manufacturability, forces or usability'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(OUT/'access-coupon-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'step_solids':len(again.Solids),'complete_enclosure':False}),flush=True)
