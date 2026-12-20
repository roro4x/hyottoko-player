"""Nominal three horizontal screws: no through-PCB mounting holes.

Thread major-diameter voids and nominal countersink cones are simplified
interfaces, not a manufactured thread model or a strength qualification.
"""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/side-fastener-study'
SRC=ROOT/'mechanical/mount-site-study/bottom-support-study.FCStd'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def V(x,y,z):return App.Vector(x,y,z)
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
source_hash=sha(SRC);doc=App.openDocument(str(SRC))
base_obj=doc.getObject('LowerShell');lid_obj=doc.getObject('UpperShell')
base=base_obj.Shape.copy();lid=lid_obj.Shape.copy()
battery=doc.getObject('UnselectedBatteryVolume');old_battery=bounds(battery.Shape)
# Explicit study variant: pack-sized envelope is unselected and is translated
# 0.9mm towards the right edge, freeing the PCB/pack partition for two bosses.
shifted=battery.Shape.copy();shifted.translate(V(.9,0,0));battery.Shape=shifted
battery.Label='UNSELECTED pack envelope shifted +0.9mm X for horizontal screw study'

placements=[('Left',V(0,-25.8,0),V(1,0,0),V(0,1,0)),
            ('Front',V(48.7,0,0),V(0,-1,0),V(1,0,0)),
            ('Rear',V(48.7,-54.7,0),V(0,1,0),V(-1,0,0))]
def matrix(origin,u,v):
 m=App.Matrix()
 m.A11=u.x;m.A21=u.y;m.A31=0
 m.A12=v.x;m.A22=v.y;m.A32=0
 m.A13=0;m.A23=0;m.A33=1
 m.A14=origin.x;m.A24=origin.y;m.A34=0
 # All three frames are proper rotations, avoiding mirrored countersinks.
 assert abs(u.x*v.y-u.y*v.x-1)<1e-8
 return m
def box(u,v,z,a,b,c):return Part.makeBox(a,b,c,V(u,v,z))
def cyl(r,length,u,z=2.75):return Part.makeCylinder(r,length,V(u,0,z),V(1,0,0))
def place(s,m):
 s=s.copy();s.transformShape(m);return s
def feature(name,shape,label):
 assert shape.isValid(),name
 o=doc.addObject('PartDesign::Feature',name);o.Shape=shape;o.Label=label;return o
ear_local=box(0,-1.6,.35,1.,3.2,4.)
lid_slot=box(-.1,-1.8,.3,1.3,3.6,4.2)
boss_local=box(1.5,-1.2,1.75,3.5,2.4,2.85).fuse(cyl(1.,.5,1.0))
# 90deg engineering seat; face opening2.4, bore1.5. Nominal max-diameter
# head2.3 seats0.05 below the exterior face; actual rim/radii remain open.
seat=Part.makeCone(1.2,.75,.45,V(0,0,2.75),V(1,0,0))
clearance=cyl(.75,1.3,-.1).fuse(seat)
thread_major_void=cyl(.6,4.1,1.0) # through boss and integral seating nose
def screw_shape(head_diameter,length):
 recess=(2.4-head_diameter)/2
 cone_h=(head_diameter-1.2)/2
 head=Part.makeCone(head_diameter/2,.6,cone_h,V(recess,0,2.75),V(1,0,0))
 return head.fuse(cyl(.6,recess+length-.6,.6))
screw_local=screw_shape(2.3,4.)
ears=[];bosses=[];screws=[];frames=[]
for name,origin,u,v in placements:
 m=matrix(origin,u,v);frames.append(m)
 lid=lid.cut(place(lid_slot,m))
 ear=place(ear_local.cut(clearance),m)
 boss=place(boss_local.cut(thread_major_void),m)
 # Cut the existing lap lip too, not just the newly added ear.
 base=base.fuse(ear).cut(place(clearance,m));lid=lid.fuse(boss)
 ears.append(ear);bosses.append(boss)
 screws.append(feature(name+'HorizontalScrew',place(screw_local,m),
                       name+' M1.2x4 nominal major-thread/90deg cone proxy; not exact part STEP'))
base=base.removeSplitter();lid=lid.removeSplitter()
for s in [base,lid]:assert s.isValid() and len(s.Solids)==1
assert base.common(lid).Volume<1e-7
# The integral annular noses bear on the side ears at u1.0. Tightening is
# not allowed to bridge the0.5mm air gap by bending the lid wall.
contact_areas=[]
for ear,boss,(_,_,axis,_) in zip(ears,bosses,placements):
 assert ear.distToShape(boss)[0]<1e-7
 probe=boss.copy();probe.translate(-.0001*axis)
 contact_areas.append(ear.common(probe).Volume/.0001)
assert all(a>1.3 for a in contact_areas),contact_areas
base_obj.Shape=base;lid_obj.Shape=lid
base_obj.Label='Lower shell: three side ears and bottom PCB supports; DRAFT'
lid_obj.Label='Lid: three horizontal screw bosses; thread strength UNQUALIFIED'
checks=[]
for o in list(doc.Objects):
 if o.Name in ['LowerShell','UpperShell'] or not hasattr(o,'Shape'):continue
 for other in [base_obj,lid_obj]:
  hit=o.Shape.common(other.Shape).Volume
  checks.append({'a':o.Name,'b':other.Name,'intersection_mm3':hit})
conflicts=[c for c in checks if c['intersection_mm3']>1e-7]
assert not conflicts,conflicts
# Metal remains outside the expanded RF reserve in XY, not merely outside
# the antenna body. This geometric check does not certify RF performance.
rf=Part.makeBox(43.2,35.4,5,V(-9.4,-21.8,0))
for o in screws:assert o.Shape.common(rf).Volume<1e-7
tolerance_checks=[]
for name,m in zip([p[0] for p in placements],frames):
 for diameter,length in [(2.3,3.75),(2.06,4.25)]:
  s=place(screw_shape(diameter,length),m)
  hits=[s.common(o.Shape).Volume for o in doc.Objects
        if hasattr(o,'Shape') and o.Name not in [x.Name for x in screws]]
  assert max(hits)<1e-7,(name,diameter,length,max(hits))
  tolerance_checks.append({'screw':name,'head_diameter_mm':diameter,'length_scenario_mm':length,
                           'head_recess_at_ideal_90deg_mm':(2.4-diameter)/2,
                           'largest_intersection_mm3':max(hits)})
shell=Part.makeCompound([base,lid]);b=shell.BoundBox
assert max(abs(a-c) for a,c in zip([b.XLength,b.YLength,b.ZLength],[86,54.7,4.9]))<1e-6
# Discrete removal positions, including the closed pose. No swept-volume
# proof for tools or arbitrary fastener geometry is claimed.
withdraw=[]
for screw,(name,origin,u,v) in zip(screws,placements):
 for distance in [.5,1.,2.,3.,4.5]:
  s=screw.Shape.copy();s.translate(-distance*u)
  hits=[s.common(o.Shape).Volume for o in doc.Objects
        if hasattr(o,'Shape') and o.Name not in [x.Name for x in screws]]
  assert max(hits)<1e-7,(name,distance,max(hits))
  withdraw.append({'screw':name,'outward_translation_mm':distance,'largest_intersection_mm3':max(hits)})
lid_lift=[]
for dz in [.1,.2,.4,.8,1.6,3.2,5.]:
 s=lid.copy();s.translate(V(0,0,dz))
 hits=[s.common(o.Shape).Volume for o in doc.Objects
       if hasattr(o,'Shape') and o.Name not in ['UpperShell',*[x.Name for x in screws]]]
 assert max(hits)<1e-7,(dz,max(hits))
 lid_lift.append({'lift_mm':dz,'largest_intersection_mm3':max(hits)})
doc.recompute();target=OUT/'side-fastener-study.FCStd';doc.saveAs(str(target))
for name,s in [('lower-side-screws-DRAFT',base),('upper-side-screws-DRAFT',lid)]:
 s.exportStep(str(OUT/(name+'.step')))
 mesh=Mesh.Mesh(s.tessellate(.03));assert mesh.isSolid();mesh.write(str(OUT/(name+'.stl')))
 step=Part.read(str(OUT/(name+'.step')));assert step.isValid() and len(step.Solids)==1
 assert abs(step.Volume-s.Volume)<1e-5
 assert Mesh.Mesh(str(OUT/(name+'.stl'))).isSolid()
App.closeDocument(doc.Name);saved=App.openDocument(str(target))
assert saved.getObject('LowerShell').Shape.isValid() and saved.getObject('UpperShell').Shape.isValid()
assert sha(SRC)==source_hash
report={'status':'THREE_HORIZONTAL_SIDE_SCREWS_NOMINAL_GEOMETRY','design_ready':False,'print_ready':False,
 'retention_strength_qualified':False,'whole_case_retention_complete':False,'main_pcb_modified':False,
 'case_outer_mm':[86,54.7,4.9],'wide_panel_thickness_mm':.4,'wide_panels_cut_for_screws':False,
 'screw_count':3,'candidate_fastener':'DIN963 M1.2x4 A2; Krepcom WN00089356',
 'screw_placements':[{'name':name,'outside_face_origin_xy_mm':[origin.x,origin.y],
                     'inward_axis_xy':[u.x,u.y],'transverse_axis_xy':[v.x,v.y]}
                    for name,origin,u,v in placements],
 'nominal_boss_to_battery_gaps_mm':[s.distToShape(shifted)[0] for s in bosses],
 'screw_geometry':'Simplified major diameter plus90degree cone; no exact rim, slot or thread solid',
 'axis_height_mm':2.75,'head_diameter_range_mm':[2.06,2.3],'head_recess_at_ideal_90deg_range_mm':[.05,.17],
 'countersink_opening_mm':2.4,'clearance_bore_mm':1.5,'ear_thickness_mm':1.,
 'minimum_nominal_ear_outer_face_ligament_mm':.4,
 'boss_size_axial_transverse_height_mm':[3.5,2.4,2.85],
 'integral_seating_nose_diameter_mm':2.,'integral_seating_nose_length_mm':.5,
 'nominal_ear_to_boss_seating_contact_areas_mm2':contact_areas,
 'contact_area_method':'0.0001mm axial witness penetration volume divided by penetration; zero nominal separation checked',
 'seating_contact_is_fdm_fit_tolerance_proof':False,
 'boss_bottom_z_mm':1.75,'boss_to_pcb_top_mask_proxy_gap_mm':1.75-1.53524,
 'thread_major_void_mm':1.2,'thread_void_is_pilot_drill_spec':False,
 'threaded_boss_is_through_hole':True,'boss_end_depth_mm':5.,'nominal_screw_tip_depth_mm':4.05,
 'length_tolerance_stress_scenario_mm':.25,'length_tolerance_is_supplier_spec':False,
 'min_tip_to_boss_end_in_length_and_head_size_scenario_mm':5.-4.42,
 'min_engagement_excluding_assumed_0p25_lead_in_mm':3.8-1.0-.25,
 'base_ear_to_lid_roof_gap_mm':.15,
 'battery_previous_bbox_mm':old_battery,'battery_shift_x_mm':.9,'battery_new_bbox_mm':bounds(shifted),
 'battery_shift_is_selected_pack_qualification':False,
 'rf_expanded_reserve_screw_intersections':0,'case_checks':checks,'case_conflicts':conflicts,
 'head_size_and_length_endpoint_checks':tolerance_checks,
 'discrete_fastener_removal_checks':withdraw,
 'discrete_lid_lift_checks_after_screw_removal':lid_lift,
 'limits':['Three screw paths only; far-right cover edge retention and panel deflection remain unresolved',
           'M1.2 PETG tapped bosses are not qualified for torque, pullout, creep or service cycles',
           'Nominal seating noses need process/fit qualification; do not tighten across an unmatched gap or infer a torque limit',
           '1.2mm cylinder represents thread major envelope, NOT a pilot drill or a usable smooth bore',
           'Countersink is idealized90deg; actual fastener head rim/angle/tolerances and seating require qualification',
           '0.4mm nominal ear ligament and0.15mm roof gap are not proven FDM tolerances',
           'Unselected battery shifted explicitly; wire/PCM/swelling and mounting space are still absent',
           'Existing underside support/mask and USB notch/tolerance limitations are unchanged',
           'Discrete screw removal and lid lift poses are not continuous swept-volume or screwdriver-access proof'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,
  ROOT/'mechanical/mount-site-study/bottom-support-check.json']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [target,*[OUT/(n+ext) for n in ['lower-side-screws-DRAFT','upper-side-screws-DRAFT'] for ext in ['.step','.stl']]]}}
(OUT/'side-fastener-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','screw_count','case_conflicts','battery_shift_x_mm']},indent=2),flush=True)
