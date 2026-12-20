"""Nominal STEP/coupon study, not a production footprint qualification."""
import FreeCAD as App, Part, json, hashlib, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from sexp import loads,child
BASE=ROOT/'mechanical/components/usb4500-reference'
step=BASE/'USB4500-03-0-A_REVA.step'
fp=BASE/'GCT_USB4500-03-0-A_REVA.kicad_mod'
s=Part.read(str(step))
# Proper rotation (det +1). Contact undersides define Z=0; stake rows
# raw Z=-2.1/-6.1 map to current footprint Y=5.15/1.15.
m=App.Matrix()
m.A11=-1;m.A12=0;m.A13=0;m.A14=.5
m.A21=0;m.A22=0;m.A23=1;m.A24=7.25
m.A31=0;m.A32=1;m.A33=0;m.A34=0
aligned=s.copy();aligned.transformShape(m)
def bbox(a):
 b=a.BoundBox
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def v(x,y,z=0):return App.Vector(x,y,z)
# Normalize source endpoint discrepancies of 0.000001mm on a 0.0001mm
# grid. Record actual maximum edit; midpoint coordinates stay unchanged.
edges=[];edits=[]
for a in loads(fp.read_text())[1:]:
 if a[0] not in ['fp_line','fp_arc'] or child(a,'layer')[1]!='Edge.Cuts':continue
 def p(key,snap=True):
  a0=child(a,key);x,y=map(float,a0[1:3])
  if snap:
   rx,ry=round(x,4),round(y,4);edits.append(((rx-x)**2+(ry-y)**2)**.5);x,y=rx,ry
  return v(x,y+5.15)
 start,end=p('start'),p('end')
 edges.append(Part.makeLine(start,end) if a[0]=='fp_line' else Part.Arc(start,p('mid',False),end).toShape())
# Close the reference U at the PCB front and extend remaining coupon boundary.
for a,b in [((-4.62,6.75),(-12,6.75)),((-12,6.75),(-12,-7.85)),
 ((-12,-7.85),(12,-7.85)),((12,-7.85),(12,6.75)),((12,6.75),(4.62,6.75))]:
 edges.append(Part.makeLine(v(*a),v(*b)))
wire=Part.Wire(Part.__sortEdges__(edges));assert wire.isClosed()
face=Part.Face(wire);assert face.isValid()
board=face.extrude(v(0,0,-.8))
for x in [-5.62,5.62]:
 for y,length in [(1.15,1.4),(5.15,1.8)]:
  d=length-.6
  slot=Part.makeBox(.6,d,1.2,v(x-.3,y-d/2,-1))
  for yy in [y-d/2,y+d/2]:slot=slot.fuse(Part.makeCylinder(.3,1.2,v(x,yy,-1)))
  board=board.cut(slot)
collision=aligned.common(board)
contacts=[]
for i,f in enumerate(s.Faces):
 if not isinstance(f.Surface,Part.Plane):continue
 b=f.BoundBox;n=f.normalAt(0,0)
 if abs(n.y+1)<1e-6 and abs(f.CenterOfMass.y)<1e-6 and b.ZMin<-7.1 and b.ZMax<-6.49:
  t=f.copy();t.transformShape(m);contacts.append((i,t))
assert len(contacts)==16
rows=[]
for label,row in [('current-row',0),('demo-row',-.3)]:
 areas=[]
 for index,f in contacts:
  b=f.BoundBox
  # Rectangle shares the tail's X interval; only longitudinal overlap is
  # evaluated here, not pin numbering, electrical clearance or solder fillet.
  pad=Part.makePlane(b.XLength,1.1,v(b.XMin,row-.55,0))
  overlap=f.common(pad).Area
  areas.append({'source_face':index,'tail_bbox_mm':bbox(f),'tail_area_mm2':f.Area,
   'longitudinal_overlap_mm':max(0,min(b.YMax,row+.55)-max(b.YMin,row-.55)),
   'projected_overlap_area_mm2':overlap,'tail_area_fraction':overlap/f.Area})
 rows.append({'case':label,'contacts':areas,'min_overlap_length_mm':min(a['longitudinal_overlap_mm'] for a in areas),
  'min_tail_area_fraction':min(a['tail_area_fraction'] for a in areas)})
report={'status':'NOMINAL_GEOMETRY_ONLY','design_ready':False,
 'alignment':{'rotation':[[-1,0,0],[0,0,1],[0,1,0]],'translation_mm':[.5,7.25,0],
 'z_datum':'16 contact underside planes raw Y=0; shell shoulder raw Y=0.0043363mm',
 'stake_row_match_mm':{'raw_z':[-6.1,-2.1],'footprint_y':[1.15,5.15]},
 'stake_side_centre_nominal_error_mm':.005110642811},
 'aligned_bbox_mm':bbox(aligned),'board_valid':board.isValid(),'board_volume_mm3':board.Volume,
 'source_endpoint_snap_max_mm':max(edits),'connector_board_intersection_mm3':collision.Volume,
 'contact_rows':rows,
 'height_budget':{'connector_nominal_mm':aligned.BoundBox.ZLength,'case_outer_mm':4.9,
  'panels_each_mm':.4,'connector_and_board_envelope_mm':max(aligned.BoundBox.ZMax,0)-min(aligned.BoundBox.ZMin,-.8),
  'nominal_remaining_total_mm':4.9-.8-(max(aligned.BoundBox.ZMax,0)-min(aligned.BoundBox.ZMin,-.8))},
 'limitations':['Independent nominal STEP; no manufacturer tolerance guarantee',
 'Contact overlap is longitudinal only; no solder strength qualification or pin identity check',
 'Cutout endpoint normalization is diagnostic only, not an approved milling profile',
 'Complete enclosure, plug clearance, RF, battery and mechanical loads not qualified'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),step,fp]}}
out=ROOT/'mechanical/reports'
assembly=Part.makeCompound([aligned,board])
export=out/'usb4500-diagnostic-assembly.step'
assembly.exportStep(str(export))
reloaded=Part.read(str(export))
print('STEP_ROUNDTRIP',json.dumps({'valid':reloaded.isValid(),'solids':len(reloaded.Solids),'before_volume':assembly.Volume,'after_volume':reloaded.Volume}),flush=True)
assert reloaded.isValid() and len(reloaded.Solids)==3
assert abs(reloaded.Volume-assembly.Volume)<1e-5
report['step_roundtrip']={'valid':reloaded.isValid(),'solids':len(reloaded.Solids),
 'volume_error_mm3':abs(reloaded.Volume-assembly.Volume),'sha256':hashlib.sha256(export.read_bytes()).hexdigest()}
doc=App.newDocument('USB4500Diagnostic')
for name,shape in [('NominalConnector',aligned),('DiagnosticCoupon',board)]:
 obj=doc.addObject('PartDesign::Feature',name);obj.Shape=shape
doc.recompute();doc.saveAs(str(out/'usb4500-diagnostic-assembly.FCStd'))
App.closeDocument(doc.Name)
(out/'usb4500-fit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','connector_board_intersection_mm3','aligned_bbox_mm','height_budget']}))
print(json.dumps([{'case':r['case'],'min_overlap_length_mm':r['min_overlap_length_mm'],'min_tail_area_fraction':r['min_tail_area_fraction']} for r in rows]))
