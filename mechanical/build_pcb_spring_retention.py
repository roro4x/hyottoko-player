"""Four rounded printed upper leaves, rear-wall pockets and two right edge locators."""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention'
SRC=ROOT/'mechanical/alps-actuator-study/alps-actuator-study.FCStd';INPUT=OUT/'native-input.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads(INPUT.read_text())
for rel,h in n['source_sha256'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(SRC));base=doc.getObject('LowerShell');lid=doc.getObject('UpperShell')
V=App.Vector
def box(x,y,z,a,b,c):return Part.makeBox(a,b,c,V(x,y,z))
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
dz=n['PCB_z_shift_from_alps_actuator_mm'];shifted=[]
for o in doc.Objects:
 if not hasattr(o,'Shape') or o.Shape.isNull() or o.Name in ['LowerShell','UpperShell','UnselectedBatteryVolume','LeadRoutingReserve1','LeadRoutingReserve2'] or o.Name.endswith('HorizontalScrew') or o.Name.endswith('PrintedPusher'):continue
 s=o.Shape.copy();s.translate(V(0,0,dz));o.Shape=s;shifted.append(o.Name)
bottom_sites=json.loads((ROOT/'mechanical/alps-actuator-study/native-input.json').read_text())['bottom_supports']
for site in bottom_sites:
 x,y=site['xy_mm'];r=site['radius_mm']
 base.Shape=base.Shape.cut(Part.makeCylinder(r+.001,.2,V(x,-y,.6)))
# Lower microSD opening follows the PCB datum while preserving the0.4mm floor.
base.Shape=base.Shape.cut(box(-.2,-40.875,1.22,1.4,11.8,.1)).removeSplitter()
def spring_face(x,raise_top=0):
 def p(u,z):return V(x,-53.7+u,z)
 edge=[]
 edge.append(Part.makeLine(p(-.4,1.7),p(1.3,1.7)))
 edge.append(Part.Arc(p(1.3,1.7),p(1.5,1.5),p(1.7,1.7)).toShape())
 for a,b in [((1.7,1.7),(1.7,2.1+raise_top)),((1.7,2.1+raise_top),(.4,2.1+raise_top))]:edge.append(Part.makeLine(p(*a),p(*b)))
 edge.append(Part.Arc(p(.4,2.1+raise_top),p(.4-.4/math.sqrt(2),2.5-.4/math.sqrt(2)+raise_top),p(0,2.5+raise_top)).toShape())
 for a,b in [((0,2.5+raise_top),(0,3.1+raise_top)),((0,3.1+raise_top),(-.4,3.1+raise_top)),((-.4,3.1+raise_top),(-.4,1.7))]:edge.append(Part.makeLine(p(*a),p(*b)))
 face=Part.Face(Part.Wire(edge));assert face.isValid();return face
spring_solids=[];pockets=[];outer_wall=[]
for i,row in enumerate(n['shoes']):
 x=row['center_x_mm'];spring=spring_face(x-1).extrude(V(2,0,0))
 assert spring.isValid() and len(spring.Solids)==1
 spring_solids.append(spring)
 pocket=box(x-1.2,-54.3,1.5,2.4,.8,.7);pockets.append(pocket)
 patch=doc.addObject('PartDesign::Feature','UpperContactBareMaskPatch'+str(i+1))
 patch.Shape=box(x-1,-52.4,1.35968,2.,.4,.03048)
 patch.Label='Assumed bare top mask at retainer shoe; not factory thickness qualification'
# Same profile on the front wall,6mm wide; reflected in Y and then shifted to front root Y=-1.0.
front=spring_face(28.).extrude(V(6,0,0))
matrix=App.Matrix();matrix.A22=-1;matrix.A24=-54.7
front.transformShape(matrix)
assert front.isValid() and len(front.Solids)==1 and front.Volume>0
spring_solids.append(front);pockets.append(box(27.8,-1.2,1.5,6.4,.8,.7))
patch=doc.addObject('PartDesign::Feature','FrontContactBareMaskPatch')
patch.Shape=box(28.,-2.7,1.35968,6.,.4,.03048)
patch.Label='Assumed bare top mask under wide front retainer; RF dielectric effect unqualified'
base_s=base.Shape.copy();lid_s=lid.Shape.copy();old_base=base_s.copy()
for p in pockets:base_s=base_s.cut(p)
locators=[]
for b in n['side_locator_boxes_kicad_xyz_mm']:
 x,y,z,X,Y,Z=b;s=box(x,-Y,z,X-x,Y-y,Z-z);locators.append(s);base_s=base_s.fuse(s)
for s in spring_solids:lid_s=lid_s.fuse(s)
base_s=base_s.removeSplitter();lid_s=lid_s.removeSplitter()
assert base_s.isValid() and lid_s.isValid() and len(base_s.Solids)==len(lid_s.Solids)==1
assert base_s.common(lid_s).Volume<1e-7
base.Shape=base_s;lid.Shape=lid_s
base.Label='Eight bottom supports + two right edge stops + five wall pockets; DRAFT'
lid.Label='Four rear + one wide front rounded upper spring retainer; DRAFT'
for row in n['shoes']:
 x=row['center_x_mm'];witness=box(x-.8,-54.7,1.6,1.6,.4,.4)
 coverage=witness.common(base_s).Volume/witness.Volume;assert coverage>.999999
 outer_wall.append({'x_mm':x,'remaining_outer_wall_mm':.4,'coverage_fraction':coverage})
front_wall=box(28.2,-.4,1.6,5.6,.4,.4)
assert front_wall.common(base_s).Volume/front_wall.Volume>.999999
outer_wall.append({'front_x_interval_mm':[28.2,33.8],'remaining_outer_wall_mm':.4,'coverage_fraction':front_wall.common(base_s).Volume/front_wall.Volume})
assert max(abs(a-b) for a,b in zip(bounds(base_s.fuse(lid_s)),[0,-54.7,0,86,0,4.9]))<1e-6
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
checks=[]
for kind,shapes in [('spring',spring_solids),('locator',locators)]:
 for i,s in enumerate(shapes):
  for o in objects:
   if o.Name==('UpperShell' if kind=='spring' else 'LowerShell'):continue
   v=s.common(o.Shape).Volume;assert v<1e-7,(kind,i,o.Name,v)
   checks.append({'kind':kind,'index':i+1,'fixed':o.Name,'intersection_mm3':v})
PCB_shift_checks=[]
for name in shifted:
 for shell in [base,lid]:
  hit=doc.getObject(name).Shape.common(shell.Shape).Volume;assert hit<1e-7,('lowered PCB',name,shell.Name,hit)
  PCB_shift_checks.append({'object':name,'shell':shell.Name,'intersection_mm3':hit})
new_gap=4.3-doc.getObject('SW3NominalActuator').Shape.BoundBox.ZMax;assert abs(new_gap-.30532)<1e-8
actuation=[];down=new_gap+.4
for i in range(3,8):
 cap=doc.getObject('SW'+str(i)+'PrintedPusher');act=doc.getObject('SW'+str(i)+'NominalActuator')
 x,y0=cap.Shape.BoundBox.Center.x,-49.5
 def c(r,z,h):return Part.makeCylinder(r,h,V(x,y0,z))
 sweep=c(3.9,3.6-down,.9+down).cut(c(2.9,3.59-down,.92+down)).fuse(c(3.9,4.3-down,.2+down)).fuse(c(3.,4.3-down,.6+down))
 for o in objects:
  if o in [cap,act]:continue
  hit=sweep.common(o.Shape).Volume;assert hit<1e-7,('new pusher stroke',cap.Name,o.Name,hit)
  actuation.append({'pusher':cap.Name,'fixed':o.Name,'intersection_mm3':hit})
# A full0.20mm lateral insertion clearance envelope for root webs must fit the pockets.
for row in n['shoes']:
 x=row['center_x_mm'];clearance=box(x-1.2,-54.3,1.5,2.4,.8,.5)
 assert clearance.common(base_s).Volume<1e-7
removal=[]
for rise in [0,.05,.1,.2,.3,.5,1.,2.,3.,5.]:
 for i,s in enumerate(spring_solids):
  moving=s.copy();moving.translate(V(0,0,rise))
  for o in objects:
   if o.Name=='UpperShell' or o.Name.endswith('PrintedPusher') or o.Name.endswith('HorizontalScrew'):continue
   v=moving.common(o.Shape).Volume;assert v<1e-7,('removal',rise,i,o.Name,v)
   removal.append({'rise_mm':rise,'spring':i+1,'fixed':o.Name,'intersection_mm3':v})
continuous_removal=[]
# Each local profile has one contiguous material interval in every vertical column.
# Its exact +Z sweep keeps the lower boundary and raises the entire upper boundary.
sweeps=[spring_face(row['center_x_mm']-1,5).extrude(V(2,0,0)) for row in n['shoes']]
front_sweep=spring_face(28.,5).extrude(V(6,0,0));front_sweep.transformShape(matrix);sweeps.append(front_sweep)
for i,(s,original) in enumerate(zip(sweeps,spring_solids)):
 assert s.isValid() and len(s.Solids)==1
 endpoint=original.copy();endpoint.translate(V(0,0,5))
 assert original.cut(s).Volume<1e-7 and endpoint.cut(s).Volume<1e-7
 for o in objects:
  if o.Name=='UpperShell' or o.Name.endswith('PrintedPusher') or o.Name.endswith('HorizontalScrew'):continue
  hit=s.common(o.Shape).Volume;assert hit<1e-7,('continuous removal',i,o.Name,hit)
  continuous_removal.append({'spring':i+1,'fixed':o.Name,'intersection_mm3':hit})
# Store local exact CAD face sampled densely for geometry provenance and FEM comparison.
face=spring_face(0);wire=face.OuterWire;poly=[]
for e in wire.OrderedEdges:
 pts=e.discretize(Deflection=.0005)
 # Follow wire orientation, then remove consecutive duplicates after conversion.
 if poly and abs(poly[-1][0]-(pts[-1].y+53.7))+abs(poly[-1][1]-pts[-1].z)<1e-7:pts=list(reversed(pts))
 for p in pts:
  uv=[p.y+53.7,p.z]
  if not poly or math.dist(uv,poly[-1])>1e-9:poly.append(uv)
if math.dist(poly[0],poly[-1])<1e-8:poly.pop()
model={'design_ready':False,'polygon_u_z_mm':poly,'CAD_face_area_mm2':face.Area,
       'out_of_plane_width_mm':2.,'root_clamp_z_mm':3.1,
       'shoe_center_u_z_mm':[1.5,1.7],'shoe_radius_mm':.2,
       'shoe_contact_plane_reference_z_mm':1.5,
       'scope':'Actual local CAD profile; plane strain/stress, isotropy and rigid root are idealizations'}
(OUT/'spring-local-model.json').write_text(json.dumps(model,indent=2)+'\n')
doc.recompute();target=OUT/'pcb-spring-retention.FCStd';doc.saveAs(str(target))
for stem,obj in [('lower-locators-pockets-DRAFT',base),('upper-spring-retention-DRAFT',lid)]:
 obj.Shape.exportStep(str(OUT/(stem+'.step')));mesh=Mesh.Mesh(obj.Shape.tessellate(.03));assert mesh.isSolid();mesh.write(str(OUT/(stem+'.stl')))
spring_solids[0].exportStep(str(OUT/'local-spring-reference.step'))
scene=[]
for o in objects:
 if o.Name not in ['LowerShell','UpperShell','NativeALPSRC_PCB']:continue
 vs,fs=o.Shape.tessellate(.06);scene.append({'name':o.Name,'vertices':[[v.x,v.y,v.z] for v in vs],'faces':fs})
(OUT/'scene-mesh.json').write_text(json.dumps(scene,separators=(',',':')))
report={'design_ready':False,'print_ready':False,'status':'NOMINAL_UPPER_RETAINERS_AND_XY_LOCATORS_FIT',
        'upper_spring_count':5,'rear_spring_count':4,'front_spring_width_mm':6.,'side_locator_count':2,'object_count':len(objects),
        'nominal_upward_free_gap_mm':n['nominal_upward_free_gap_mm'],
        'PCB_FCu_z_mm':1.39468,'bottom_support_top_z_mm':.6,'PCB_shift_from_parent_mm':dz,
        'microSD_port_lower_z_mm':1.22,'nominal_pusher_lost_motion_mm':new_gap,
        'shifted_PCB_case_checks':PCB_shift_checks,'continuous_updated_actuation_checks':actuation,
        'remaining_outer_wall_checks':outer_wall,'new_body_checks':checks,'sampled_removal_checks':removal,
        'continuous_spring_removal_checks':continuous_removal,
        'nominal_X_clearance_to_left_wall_mm':.2,'nominal_X_clearance_to_right_stops_mm':.2,
        'limits':['No preload at nominal dimensions: upward travel0.10984mm before shoe contact',
                  'Spring elastic/contact/load qualification follows separately; root frame is not simulated here',
                  'Rear wall locally reduced to0.4mm; FDM and shell strength not qualified',
                  'Global button tolerance chain, battery and other inherited issues remain open'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,INPUT]},
        'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [target,OUT/'spring-local-model.json',OUT/'local-spring-reference.step']}}
(OUT/'assembly-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'objects':len(objects),'checks':len(checks),'removal_checks':len(removal)},indent=2))
