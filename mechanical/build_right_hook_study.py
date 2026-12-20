"""Rigid right-edge hooks and sampled slide/tilt assembly path.

No snap deflection is assumed. Nominal geometry only; strength, print
tolerances and a continuous swept-volume proof remain separate work.
"""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/right-hook-study';OUT.mkdir(exist_ok=True)
SRC=ROOT/'mechanical/side-fastener-study/side-fastener-study.FCStd'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def V(x,y,z):return App.Vector(x,y,z)
def box(x,y,z,l,w,h):return Part.makeBox(l,w,h,V(x,y,z))
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
source_hash=sha(SRC);doc=App.openDocument(str(SRC))
base_obj=doc.getObject('LowerShell');lid_obj=doc.getObject('UpperShell')
base=base_obj.Shape.copy();lid=lid_obj.Shape.copy()
# Shorten the ordinary lap lip and bevel the outer lower wall edge for
# tilted entry from ABOVE/INSIDE. The original outer base wall remains.
lid=lid.cut(box(84.7,-54.8,2.0,1.4,54.9,.55))
chamfer=Part.Face(Part.makePolygon([V(85.6,-54.8,3.1),V(86.1,-54.8,3.1),
                                  V(86.1,-54.8,3.5),V(85.6,-54.8,3.1)])).extrude(V(0,54.9,0))
lid=lid.cut(chamfer)
hook_rows=[];toe_shapes=[]
for center_y in [-13.,-41.]:
 # Keeper fuses to the existing outer lap lip. There is no external side
 # entry window and no removal of the lower shell's ordinary side wall.
 keeper=box(85.3,center_y-4.,2.75,.7,8.,.35)
 base=base.fuse(keeper)
 lid=lid.cut(box(85.2,center_y-4.2,2.,.9,8.4,1.45))
 # This inner printed backer spans the entire local joint, closing the
 # recess behind the keeper rather than leaving an open side window.
 root=box(84.8,center_y-4.4,2.55,.4,8.8,2.05)
 points=[(85.2,2.25),(85.5,2.25),(85.5,2.55),(85.0,2.55),(85.0,2.45),(85.2,2.25)]
 toe=Part.Face(Part.makePolygon([V(x,center_y-2.6,z) for x,z in points])).extrude(V(0,5.2,0))
 hook=root.fuse(toe);lid=lid.fuse(hook);toe_shapes.append(toe)
 hook_rows.append({'center_case_y_mm':center_y,'root_bbox_mm':bounds(root),'toe_bbox_mm':bounds(toe),
                   'toe_profile_x_z_mm':points,
                   'hook_xz_vertices_mm':sorted({(v.Point.x,v.Point.z) for shape in [root,toe] for v in shape.Vertexes}),
                   'keeper_bbox_mm':bounds(keeper),'nominal_battery_gap_mm':hook.distToShape(doc.getObject('UnselectedBatteryVolume').Shape)[0]})
base=base.removeSplitter();lid=lid.removeSplitter()
for name,s in [('base',base),('lid',lid)]:assert s.isValid() and len(s.Solids)==1,(name,len(s.Solids))
assert base.common(lid).Volume<1e-7
base_obj.Shape=base;lid_obj.Shape=lid
base_obj.Label='Lower shell: two rigid right-edge keepers and side screw ears; DRAFT'
lid_obj.Label='Lid: rigid right-edge hooks; slide/tilt assembly study; DRAFT'
closed_checks=[]
for o in doc.Objects:
 if not hasattr(o,'Shape') or o.Name in ['LowerShell','UpperShell']:continue
 for other in [base_obj,lid_obj]:
  hit=o.Shape.common(other.Shape).Volume
  closed_checks.append({'a':o.Name,'b':other.Name,'intersection_mm3':hit})
conflicts=[c for c in closed_checks if c['intersection_mm3']>1e-7]
assert not conflicts,conflicts
outer=Part.makeCompound([base,lid]).BoundBox
assert max(abs(a-b) for a,b in zip([outer.XLength,outer.YLength,outer.ZLength],[86,54.7,4.9]))<1e-6
# Nominal vertical lift must be blocked by each keeper: otherwise a hook
# which merely looks engaged could be an ineffective decorative feature.
retention_checks=[]
for row,toe_shape in zip(hook_rows,toe_shapes):
 y=row['center_case_y_mm']
 toe=toe_shape.copy();toe.translate(V(0,0,.25))
 hit=toe.common(base).Volume;assert hit>.04,hit
 retention_checks.append({'center_y_mm':y,'vertical_lift_mm':.25,'blocked_intersection_mm3':hit})
# Pushers are held with the lid during this geometric assembly exercise.
# This does not qualify their actual captivity, actuation or installation.
moving_names=['UpperShell']+[f'SW{i}PrintedPusher' for i in range(3,8)]
removed=[n+'HorizontalScrew' for n in ['Left','Front','Rear']]
moving=Part.makeCompound([doc.getObject(n).Shape for n in moving_names])
static=[o for o in doc.Objects if hasattr(o,'Shape') and o.Name not in moving_names+removed]
def overlaps(a,b):
 return all(min(getattr(a,n+'Max'),getattr(b,n+'Max'))-max(getattr(a,n+'Min'),getattr(b,n+'Min'))>1e-8 for n in ['X','Y','Z'])
poses=[]
ENTRY_ANGLE=65.;ENTRY_X=0.
def rotation_lift(angle):
 if angle<1e-9:return .15
 theta=math.radians(angle);s=math.sin(theta);c=math.cos(theta)
 # Bounds for the critical right section. The whole body is checked below.
 upper=.2/c+.08*math.tan(theta)
 lower=max(.1,.35-.08/math.tan(theta))
 for dx in [ENTRY_X,.02]:
  a=(.8-dx-.03*s)/(c+.8*s)
  lower=max(lower,.2+a*s-(.03+.8*a)*c)
 assert upper>lower,(angle,lower,upper)
 return (lower+upper)/2
entry_lift=rotation_lift(ENTRY_ANGLE)
for i in range(13):poses.append(('enter_from_above',ENTRY_ANGLE,ENTRY_X,3.-(3.-entry_lift)*i/12))
for i in range(1,10):poses.append(('engage',ENTRY_ANGLE,ENTRY_X+(.02-ENTRY_X)*i/9,entry_lift))
for i in range(1,66):
 angle=ENTRY_ANGLE-i
 poses.append(('rotate',angle,.02,rotation_lift(angle)))
for i in range(1,7):poses.append(('lower',0.,.02,.15-.15*i/6))
for i in range(1,5):poses.append(('seat',0.,.02-.02*i/4,0.))
path=[];path_conflicts=[]
for phase,angle,dx,dz in poses:
 s=moving.copy();s.rotate(V(85.2,0,2.75),V(0,1,0),angle);s.translate(V(dx,0,dz))
 hits=[]
 for o in static:
  if not overlaps(s.BoundBox,o.Shape.BoundBox):continue
  volume=s.common(o.Shape).Volume
  if volume>1e-7:hits.append({'object':o.Name,'intersection_mm3':volume})
 row={'phase':phase,'angle_deg':angle,'shift_x_mm':dx,'lift_z_mm':dz,'conflicts':hits}
 path.append(row)
 if hits:path_conflicts.append(row)
doc.recompute();target=OUT/'right-hook-study.FCStd';doc.saveAs(str(target))
for name,s in [('lower-right-hooks-DRAFT',base),('upper-right-hooks-DRAFT',lid)]:
 s.exportStep(str(OUT/(name+'.step')))
 mesh=Mesh.Mesh(s.tessellate(.03));assert mesh.isSolid();mesh.write(str(OUT/(name+'.stl')))
assert sha(SRC)==source_hash
report={'status':'RIGID_HOOK_PATH_SCREEN_PASS' if not path_conflicts else 'RIGID_HOOK_PATH_REQUIRES_REVISION',
 'design_ready':False,'print_ready':False,'main_pcb_modified':False,'retention_strength_qualified':False,
 'case_outer_mm':[86,54.7,4.9],'wide_panels_modified':False,'hook_count':2,'hooks':hook_rows,
 'ordinary_right_edge_joint':'shortened inner lap starts at2.55mm; outer lower lid edge has0.32mm assembly bevel',
 'nominal_toe_keeper_vertical_gap_mm':.2,'nominal_root_keeper_radial_gap_mm':.1,
 'nominal_horizontal_capture_overlap_mm':.2,'nominal_toe_to_original_base_wall_gap_mm':.1,
 'keeper_vertical_thickness_mm':.35,'assembly_axis_x_z_mm':[85.2,2.75],
 'toe_maximum_vertical_thickness_mm':.3,
 'local_keeper_to_upper_outer_wall_gap_mm':.35,
 'entry_angle_deg':ENTRY_ANGLE,'entry_shift_x_mm':ENTRY_X,'entry_final_lift_mm':entry_lift,
 'nominal_kinematic_retention_checks':retention_checks,
 'closed_case_checks':closed_checks,'closed_case_conflicts':conflicts,
 'moving_with_lid':moving_names,'removed_before_path':removed,
 'sampled_assembly_path':path,'sampled_assembly_conflicts':path_conflicts,
 'continuous_path_certified':False,
 'limits':['Rigid hooks only; strength, FDM minima, creep, retention load and warpage not qualified',
           'Sampled poses are not a continuous swept-volume proof or validated production tolerances',
           'Shortened lap, bevel and local moving clearances are enclosure joints, not seals',
           'Pushers move rigidly with lid as an assembly assumption; actual installation/captivity unqualified',
           'Battery remains unselected; all prior screw/thread, PCB datum and USB limitations persist'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,
  ROOT/'mechanical/side-fastener-study/side-fastener-check.json']}}
(OUT/'right-hook-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'poses':len(path),'path_conflicts':path_conflicts[:4],'closed_conflicts':conflicts},indent=2),flush=True)
