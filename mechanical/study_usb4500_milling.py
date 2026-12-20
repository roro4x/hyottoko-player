"""Compare nominal U-slot and swept-tool reliefs; no manufacturing release."""
import FreeCAD as App,Part,json,hashlib,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/reports/usb4500-milling';OUT.mkdir(exist_ok=True)
STEP=ROOT/'mechanical/components/usb4500-reference/USB4500-03-0-A_REVA.step'
prior=ROOT/'mechanical/reports/usb4500-fit.json'
ref=json.loads(prior.read_text())
assert hashlib.sha256(STEP.read_bytes()).hexdigest()==ref['source_sha256'][str(STEP.relative_to(ROOT))]
m=App.Matrix();rot=ref['alignment']['rotation'];trans=ref['alignment']['translation_mm']
for i in range(3):
 for j in range(3):setattr(m,f'A{i+1}{j+1}',rot[i][j])
 setattr(m,f'A{i+1}4',trans[i])
connector=Part.read(str(STEP));connector.transformShape(m)
def v(x,y,z=-1):return App.Vector(x,y,z)
def bbox(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def capsule(a,b,r):
 dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
 shape=Part.makeBox(length,2*r,2,v(0,-r))
 shape.rotate(v(0,0),App.Vector(0,0,1),math.degrees(math.atan2(dy,dx)))
 shape.translate(App.Vector(a[0],a[1],0))
 return shape.fuse(Part.makeCylinder(r,2,v(*a))).fuse(Part.makeCylinder(r,2,v(*b)))
def cutout(radius,relief=False):
 w=4.62;y=.55;front=9
 s=Part.makeBox(2*(w-radius),front-y,2,v(-w+radius,y))
 s=s.fuse(Part.makeBox(2*w,front-y-radius,2,v(-w,y+radius)))
 for sign in [-1,1]:
  s=s.fuse(Part.makeCylinder(radius,2,v(sign*(w-radius),y+radius)))
  if relief:s=s.fuse(capsule((sign*(w-radius),y+radius),(sign*4.25,.75),radius))
 return s.removeSplitter()
base=Part.makeBox(24,14.6,.8,v(-12,-7.85,-.8))
for x in [-5.62,5.62]:
 for y,length in [(1.15,1.4),(5.15,1.8)]:
  base=base.cut(capsule((x,y-(length-.6)/2),(x,y+(length-.6)/2),.3))
rows=[]
for name,r,relief in [('rounded-r025',.25,False),('rounded-r050',.5,False),('relieved-r050',.5,True)]:
 opening=cutout(r,relief);board=base.cut(opening).removeSplitter();hit=connector.common(board)
 assert board.isValid() and len(board.Solids)==1
 p=OUT/(name+'.step');assembly=Part.makeCompound([connector,board]);assembly.exportStep(str(p))
 reload=Part.read(str(p));assert reload.isValid() and len(reload.Solids)==3
 record={'case':name,'cutter_radius_mm':r,'nominal_intersection_mm3':hit.Volume,
  'nominal_intersection_bbox_mm':bbox(hit) if hit.Volume>1e-8 else None,
  'board_valid':board.isValid(),'step_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
  'relief_centre_mm':[[sign*4.25,.75] for sign in [-1,1]] if relief else [],
  'contact_row_shift_mm':0,'flat_cut_back_y_mm':.55}
 # Distances from relief/slot to a solid representing a copper land are
 # geometric distances only. Rectangular bounds are conservative for oval SH.
 lands=[]
 for x,width in [(-3.2,.6),(-2.4,.6),(-1.75,.3),(-1.25,.3),(-.75,.3),(-.25,.3),(.25,.3),(.75,.3),(1.25,.3),(1.75,.3),(2.4,.6),(3.2,.6)]:
  copper=Part.makeBox(width,1.1,.01,v(x-width/2,-.55,0))
  lands.append(opening.distToShape(copper)[0])
 shell=[]
 for x in [-5.62,5.62]:
  for y,length in [(1.15,1.8),(5.15,2.2)]:
   copper=Part.makeBox(1,length,.01,v(x-.5,y-length/2,0))
   shell.append(opening.distToShape(copper)[0])
 record.update({'contact_copper_to_opening_min_mm':min(lands),'shell_copper_bbox_to_opening_min_mm':min(shell)})
 rows.append(record)
 print(json.dumps(record),flush=True)
# Drawing A1: independent worst-case stack, not a correlated production model.
# Rear body relative to front stake row: 2.10 - 6.5. All positive/negative
# signs are retained; a larger negative rear coordinate needs a deeper opening.
chain={'nominal_body_rear_y_mm':5.15+2.10-6.5,
 'body_rear_y_interval_from_component_dimensions_mm':[5.15+(2.10-.20)-(6.5+.30),5.15+(2.10+.20)-(6.5-.30)],
 'flat_back_y_mm':.55,'nominal_body_to_flat_edge_mm':.20,
 'independent_component_worst_body_to_flat_edge_mm':(5.15+1.90-6.8)-.55,
 'pcb_profile_and_placement_tolerance_added':False,
 'interpretation':'Conservative independent drawing dimensions do not guarantee rear clearance; does not prove physical incompatibility or statistical yield.'}
report={'status':'NOMINAL_MILLING_STUDY_ONLY','design_ready':False,'cases':rows,
 'longitudinal_tolerance_chain':chain,
 'manufacturing':{'standard_routed_copper_clearance_mm':.2,
 'source':'https://jlcpcb.com/capabilities/Capab',
 'edge_copper_special_note_source':'https://www.eurocircuits.com/technical-guidelines/pcb-design-guidelines/copper-layers/',
 'selected_fabricator':None,'delivery_to_russia_qualified':False},
 'limitations':['All candidates retain zero gap at contact land front ends',
 'Swept tool nominal geometry does not prove CAM approval, milling tolerance or strength',
 'Connector tolerances are not represented by scaling or distorting the nominal STEP',
 'No enclosure, pin identity, paste/assembly, RF or battery qualification'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),STEP,prior,ROOT/'docs/datasheets/gct-usb4500-drawing.pdf']}}
(OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
