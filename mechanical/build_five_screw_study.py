"""Conditional AKY0300 body + five horizontal screws; no manufacturing approval."""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/five-screw-case-study'
SRC=ROOT/'mechanical/side-fastener-study/side-fastener-study.FCStd'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def V(x,y,z=0):return App.Vector(x,y,z)
def box(x,y,z,a,b,c):return Part.makeBox(a,b,c,V(x,y,z))
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def matrix(origin,u,v):
 m=App.Matrix();m.A11=u.x;m.A21=u.y;m.A12=v.x;m.A22=v.y
 m.A14=origin.x;m.A24=origin.y
 assert abs(u.x*v.y-u.y*v.x-1)<1e-8
 return m
def place(s,m):
 s=s.copy();s.transformShape(m);return s
def cyl(r,length,u):return Part.makeCylinder(r,length,V(u,0,2.75),V(1,0,0))
def screw(d,L):
 recess=(2.4-d)/2
 return Part.makeCone(d/2,.6,(d-1.2)/2,V(recess,0,2.75),V(1,0,0)).fuse(cyl(.6,recess+L-.6,.6))
source_hash=sha(SRC);doc=App.openDocument(str(SRC))
def feature(name,s,label):
 assert s.isValid() and len(s.Solids)==1,name
 o=doc.addObject('PartDesign::Feature',name);o.Shape=s;o.Label=label;return o
base_obj=doc.getObject('LowerShell');lid_obj=doc.getObject('UpperShell')
base=base_obj.Shape.copy();lid=lid_obj.Shape.copy();old_lid=lid.copy();old_base=base.copy()
battery=doc.getObject('UnselectedBatteryVolume');battery.Shape=box(50.1,-50.5,.65,31,42.5,3.5)
battery.Label='AKY0300 candidate body under300gf; free state/leads NOT qualified'
placements=[('Left',V(0,-25.8),V(1,0),V(0,1),5.),
 ('Front',V(48.7,0),V(0,-1),V(1,0),5.),
 ('Rear',V(48.7,-54.7),V(0,1),V(-1,0),5.),
 ('RightFront',V(86,-14),V(-1,0),V(0,-1),4.7),
 ('RightRear',V(86,-41),V(-1,0),V(0,-1),4.7)]
frames=[matrix(p[1],p[2],p[3]) for p in placements]
slot=box(-.1,-1.8,.3,1.3,3.6,4.2)
clearance=cyl(.75,1.3,-.1).fuse(Part.makeCone(1.2,.75,.45,V(0,0,2.75),V(1,0,0)))
contacts=[];bosses=[]
for (name,origin,u,v,end),m in zip(placements,frames):
 ear=place(box(0,-1.6,.35,1.,3.2,4.).cut(clearance),m)
 boss=place(box(1.5,-1.2,1.75,end-1.5,2.4,2.85).fuse(cyl(1.,.5,1.)).cut(cyl(.6,end-.9,1.)),m)
 bosses.append(boss)
 if name.startswith('Right'):
  base=base.fuse(ear).cut(place(clearance,m));lid=lid.cut(place(slot,m)).fuse(boss)
  feature(name+'HorizontalScrew',place(screw(2.3,4),m),name+' M1.2x4 nominal proxy')
 assert ear.distToShape(boss)[0]<1e-7
 probe=boss.copy();probe.translate(-.0001*u)
 contacts.append(ear.common(probe).Volume/.0001)
base=base.removeSplitter();lid=lid.removeSplitter()
for s in [base,lid]:assert s.isValid() and len(s.Solids)==1
base_obj.Shape=base;lid_obj.Shape=lid
base_obj.Label='Five side ears + PCB bottom supports; DRAFT'
lid_obj.Label='Five side screw bosses; vertical removal; strength UNQUALIFIED'
# Routing reserves are not physical cable selections, solder joints or connector models.
# No polarity or exact pack terminal location is inferred from the schematic drawing.
wire_lengths=[]
for i,z in enumerate([2.25,3.55]):
 p0=V(80.5,-8,z);p1=V(80.5,-5.5,z);p2=V(77.5,-2.5,z)
 p3=V(56.9,-2.5,z);p4=V(48.9,-10.5,z);p5=V(48.9,-41,z)
 edges=[Part.makeLine(p0,p1),Part.Arc(p1,V(77.5+3/math.sqrt(2),-5.5+3/math.sqrt(2),z),p2).toShape(),
        Part.makeLine(p2,p3),Part.Arc(p3,V(56.9-8/math.sqrt(2),-10.5+8/math.sqrt(2),z),p4).toShape(),Part.makeLine(p4,p5)]
 path=Part.Wire(edges);profile=Part.Wire([Part.makeCircle(.6,p0,V(0,1,0))])
 reserve=path.makePipeShell([profile],True,False)
 feature('LeadRoutingReserve'+str(i+1),reserve,'Unqualified diameter1.2 routing reserve; connector transition ABSENT')
 wire_lengths.append(path.Length)
doc.recompute()
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
screws=[o for o in objects if o.Name.endswith('HorizontalScrew')]
pushers=[o for o in objects if o.Name.endswith('PrintedPusher')]
assert len(screws)==5 and len(pushers)==5
checks=[]
# Existing envelope overlaps are inherited, but all new bodies and case interfaces checked.
new_names={'LeadRoutingReserve1','LeadRoutingReserve2','UnselectedBatteryVolume',*[o.Name for o in screws]}
for i,a in enumerate(objects):
 for b in objects[i+1:]:
  if a.Name not in new_names and b.Name not in new_names and a.Name not in ['LowerShell','UpperShell'] and b.Name not in ['LowerShell','UpperShell']:continue
  hit=a.Shape.common(b.Shape).Volume
  checks.append({'a':a.Name,'b':b.Name,'intersection_mm3':hit})
conflicts=[c for c in checks if c['intersection_mm3']>1e-7];assert not conflicts,conflicts
rf=box(-9.4,-21.8,0,43.2,35.4,5)
assert all(o.Shape.common(rf).Volume<1e-7 for o in screws)
endpoints=[]
for p,m in zip(placements,frames):
 for d,L in [(2.3,3.75),(2.06,4.25)]:
  s=place(screw(d,L),m)
  hit=max(s.common(o.Shape).Volume for o in objects if o not in screws)
  assert hit<1e-7,(p[0],d,L,hit)
  endpoints.append({'name':p[0],'head_mm':d,'length_scenario_mm':L,'max_intersection_mm3':hit})
# Continuous +Z opening proof, using a conservative union of vertical prisms.
# First prove coverage at t=0; extruding each cover upward covers every t in[0,5].
def rounded(inset,z,h):
 s=box(inset,-54.7+inset,z,86-2*inset,54.7-2*inset,h)
 edges=[e for e in s.Edges if len(e.Vertexes)==2 and abs(e.Vertexes[1].Point.z-e.Vertexes[0].Point.z)>.99*h]
 return s.makeFillet(1.2-inset,edges)
def ring(a,b,z,h):return rounded(a,z,h).cut(rounded(b,z-.1,h+.2))
card=json.loads((ROOT/'mechanical/sd-card-access-study/access-coupon-check.json').read_text())
sx,sy,sz,sX,sY,sZ=card['draft_port_cut_bbox_xyz_mm']
def cover(lift):
 parts=[rounded(0,4.5,.4+lift)]
 for a,b,z,h in [(.6,1,2.15,.95),(0,1,3.1,.4),(0,1,3.5,1.)]:
  s=ring(a,b,z,h+lift).cut(box(35.4,-1.2,z-.1,9.8,1.4,h+lift+.2))
  if z<3.5:s=s.cut(box(-.2,-sY,z-.1,1.4,sY-sy,h+lift+.2))
  for m in frames:s=s.cut(place(box(-.1,-1.8,z-.1,1.3,3.6,h+lift+.2),m))
  parts.append(s)
 for p,m in zip(placements,frames):
  parts.append(place(box(1.5,-1.2,1.75,p[4]-1.5,2.4,2.85+lift),m))
  parts.append(place(box(1.,-1.,1.75,.5,2.,2.+lift),m))
 for o in pushers:
  b=o.Shape.BoundBox;parts.append(Part.makeCylinder(2.6,1.63+lift,V((b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2,3.17)))
 result=parts[0]
 for s in parts[1:]:result=result.fuse(s)
 return result
nominal_cover=cover(0);swept_cover=cover(5)
moving=[lid_obj,*pushers];fixed=[o for o in objects if o not in [*moving,*screws]]
coverage=[{'name':o.Name,'uncovered_mm3':o.Shape.cut(nominal_cover).Volume} for o in moving]
assert all(c['uncovered_mm3']<1e-7 for c in coverage),coverage
sweep_checks=[{'name':o.Name,'intersection_mm3':swept_cover.common(o.Shape).Volume} for o in fixed]
for label,key in [('InsertedSDConditional','card_access_envelope_bbox_xyz_mm'),('SDWithdrawalConditional','withdrawal_sweep_bbox_xyz_mm')]:
 x,y,z,X,Y,Z=card[key];s=box(x,-Y,z,X-x,Y-y,Z-z)
 sweep_checks.append({'name':label,'intersection_mm3':swept_cover.common(s).Volume})
assert all(c['intersection_mm3']<1e-7 for c in sweep_checks),[c for c in sweep_checks if c['intersection_mm3']>1e-7]
# Wide skins must match the prior closed case, except existing pusher holes.
panel_checks=[]
for label,current,old,z in [('Lower',base,old_base,0),('Upper',lid,old_lid,4.5)]:
 region=box(-1,-56,z,88,58,.4)
 a=current.common(region);b=old.common(region)
 row={'panel':label,'added_mm3':a.cut(b).Volume,'removed_mm3':b.cut(a).Volume};panel_checks.append(row)
 assert max(row['added_mm3'],row['removed_mm3'])<1e-7,row
bbox=bounds(Part.makeCompound([base,lid]));assert max(abs(a-b) for a,b in zip(bbox,[0,-54.7,0,86,0,4.9]))<1e-6
file=OUT/'five-screw-study.FCStd';doc.recompute();doc.saveAs(str(file))
exports=[]
for name,s in [('lower-five-screws-DRAFT',base),('upper-five-screws-DRAFT',lid)]:
 p=OUT/(name+'.step');s.exportStep(str(p));exports.append(p)
 mesh=Mesh.Mesh(s.tessellate(.03));assert mesh.isSolid();p=OUT/(name+'.stl');mesh.write(str(p));exports.append(p)
# Geometry extracted for plots from saved assembly, never from guessed decorative shapes.
App.closeDocument(doc.Name);saved=App.openDocument(str(file))
for o in saved.Objects:
 if hasattr(o,'Shape') and not o.Shape.isNull():assert o.Shape.isValid(),o.Name
for p in exports:
 if p.suffix=='.step':
  s=Part.read(str(p));assert s.isValid() and len(s.Solids)==1
 else:assert Mesh.Mesh(str(p)).isSolid()
scene=[]
for o in saved.Objects:
 if not hasattr(o,'Shape') or o.Shape.isNull():continue
 verts,faces=o.Shape.tessellate(.06)
 scene.append({'name':o.Name,'vertices':[[p.x,p.y,p.z] for p in verts],'faces':faces,'bounds':bounds(o.Shape)})
(OUT/'scene-mesh.json').write_text(json.dumps(scene))
assert sha(SRC)==source_hash
report={'status':'FIVE_SIDE_SCREWS_CONDITIONAL_GEOMETRY_PASS','design_ready':False,'print_ready':False,
 'main_pcb_modified':False,'battery_bom_selected':False,'strength_qualified':False,
 'case_outer_mm':[86,54.7,4.9],'panel_mm':.4,'screw_count':5,'object_count':len(objects),
 'battery_body_bbox_mm':bounds(battery.Shape) if False else [50.1,-50.5,.65,81.1,-8.,4.15],
 'battery_body_measurement_force_gf':300,'battery_free_state_envelope_qualified':False,
 'boss_battery_gaps_mm':[b.distToShape(saved.getObject('UnselectedBatteryVolume').Shape)[0] for b in bosses],
 'seating_contact_areas_mm2':contacts,'new_boss_end_mm':4.7,'tip_end_min_margin_scenario_mm':.28,
 'length_plus_minus_0p25_is_supplier_spec':False,'thread_major_void_is_pilot_drill':False,
 'wire_reserve_diameter_mm':1.2,'wire_reserve_centerline_lengths_mm':wire_lengths,
 'wire_reserve_is_actual_selected_cable':False,'wire_reserve_transition_to_J2_present':False,
 'case_and_new_body_checks':checks,'case_conflicts':conflicts,'head_length_endpoint_checks':endpoints,
 'panel_boolean_checks':panel_checks,'opening_sweep_lift_interval_mm':[0,5],
 'opening_coverage_checks':coverage,'opening_swept_cover_checks':sweep_checks,
 'continuous_opening_proof_scope':'All saved lid and five pushers within conservative vertical prism cover; +Z translation0..5mm after all five screws removed. Zero positive intersection allows exact face contact. Conditional nominal geometry only; no print tolerance or screwdriver sweep proof.',
 'limits':['Body max dimensions measured under300gf, not free-state swelling clearance',
 'Actual battery320mA limit, charger103mA profile and temperature range require electrical review',
 'AWG24 factory leads and JST SYP housing do not directly match board ACH; transition absent',
 'M1.2 thread pullout, torque, PETG creep and0.4mm panel stiffness remain unqualified',
 'Diagnostic USB PCB notch only; authoritative PCB/copper unchanged',
 'PCB upper retention, pusher strokes, SW1 actuator, light path and component maximum models remain open'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,OUT/'battery-candidate.json',ROOT/'mechanical/side-fastener-study/fastener-source.json']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [file,*exports,OUT/'scene-mesh.json']}}
(OUT/'five-screw-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','object_count','boss_battery_gaps_mm','wire_reserve_centerline_lengths_mm']},indent=2),flush=True)
