"""Conditional LP383450 body with reversible right hooks; test the inherited assembly path."""
from pathlib import Path
import json,hashlib,math
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/robiton-hook-candidate';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();V=App.Vector
sources=[Path(__file__)]
for directory in ['mechanical/pwm-draft','mechanical/side-fastener-study','mechanical/five-screw-case-study','mechanical/right-hook-study']:
    mp=ROOT/directory/'artifact-manifest.json';sources.append(mp)
    for rel,h in json.loads(mp.read_text())['files'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(ROOT/'mechanical/pwm-draft/pwm-draft.FCStd'))
three=App.openDocument(str(ROOT/'mechanical/side-fastener-study/side-fastener-study.FCStd'))
five=App.openDocument(str(ROOT/'mechanical/five-screw-case-study/five-screw-study.FCStd'))
def box(x,y,z,a,b,c):return Part.makeBox(a,b,c,V(x,y,z))
for name in ['LowerShell','UpperShell']:
    a=three.getObject(name).Shape;b=five.getObject(name).Shape
    current=doc.getObject(name)
    current.Shape=current.Shape.cut(b.cut(a)).fuse(a.cut(b)).removeSplitter()
for name in ['RightFrontHorizontalScrew','RightRearHorizontalScrew','LeadRoutingReserve1','LeadRoutingReserve2']:doc.removeObject(name)
base=doc.getObject('LowerShell').Shape;lid=doc.getObject('UpperShell').Shape
lid=lid.cut(box(84.7,-54.8,2.,1.4,54.9,.55))
bevel=Part.Face(Part.makePolygon([V(85.6,-54.8,3.1),V(86.1,-54.8,3.1),V(86.1,-54.8,3.5),V(85.6,-54.8,3.1)])).extrude(V(0,54.9,0))
lid=lid.cut(bevel)
for y in [-13.,-41.]:
    base=base.fuse(box(85.3,y-4,2.75,.7,8,.35))
    lid=lid.cut(box(85.2,y-4.2,2.,.9,8.4,1.45))
    root=box(84.8,y-4.4,2.55,.4,8.8,2.05)
    points=[(85.2,2.25),(85.5,2.25),(85.5,2.55),(85.,2.55),(85.,2.45),(85.2,2.25)]
    toe=Part.Face(Part.makePolygon([V(x,y-2.6,z) for x,z in points])).extrude(V(0,5.2,0))
    lid=lid.fuse(root).fuse(toe)
base=base.removeSplitter();lid=lid.removeSplitter()
for s in [base,lid]:assert s.isValid() and len(s.Solids)==1
doc.getObject('LowerShell').Shape=base;doc.getObject('UpperShell').Shape=lid
doc.getObject('UnselectedBatteryVolume').Shape=box(50.1,-52.85,.55,34.5,51.,3.8)
doc.getObject('UnselectedBatteryVolume').Label='UNSELECTED LP383450 conservative 51mm body; exact delivery/leads/expansion open'
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
checks=[]
new={'LowerShell','UpperShell','UnselectedBatteryVolume'}
for i,a in enumerate(objects):
    for b in objects[i+1:]:
        if a.Name not in new and b.Name not in new:continue
        hit=a.Shape.common(b.Shape).Volume
        checks.append({'a':a.Name,'b':b.Name,'intersection_mm3':hit})
nominal_conflicts=[x for x in checks if x['intersection_mm3']>1e-7]
# Same candidate insertion path as the older hooks, now checked against this assembly.
moving_names=['UpperShell']+[f'SW{i}PrintedPusher' for i in range(3,8)]
moving=Part.makeCompound([doc.getObject(n).Shape for n in moving_names])
static=[o for o in objects if o.Name not in moving_names and not o.Name.endswith('HorizontalScrew')]
def lift(angle):
    if angle<1e-9:return .15
    s=math.sin(math.radians(angle));c=math.cos(math.radians(angle))
    upper=.2/c+.08*math.tan(math.radians(angle));lower=max(.1,.35-.08/math.tan(math.radians(angle)))
    for dx in [0.,.02]:
        a=(.8-dx-.03*s)/(c+.8*s);lower=max(lower,.2+a*s-(.03+.8*a)*c)
    assert upper>lower
    return (upper+lower)/2
entry=lift(65.);poses=[('enter',65.,0.,3.-(3.-entry)*i/12) for i in range(13)]
poses += [('engage',65.,.02*i/9,entry) for i in range(1,10)]
poses += [('rotate',float(a),.02,lift(a)) for a in range(64,-1,-1)]
poses += [('lower',0.,.02,.15-.15*i/6) for i in range(1,7)]
poses += [('seat',0.,.02-.02*i/4,0.) for i in range(1,5)]
path=[]
for phase,angle,dx,dz in poses:
    s=moving.copy();s.rotate(V(85.2,0,2.75),V(0,1,0),angle);s.translate(V(dx,0,dz));bb=s.BoundBox;hits=[]
    for o in static:
        ob=o.Shape.BoundBox
        if any(min(getattr(bb,k+'Max'),getattr(ob,k+'Max'))-max(getattr(bb,k+'Min'),getattr(ob,k+'Min'))<=1e-8 for k in ['X','Y','Z']):continue
        volume=s.common(o.Shape).Volume
        if volume>1e-7:hits.append({'object':o.Name,'intersection_mm3':volume})
    path.append({'phase':phase,'angle_deg':angle,'dx_mm':dx,'dz_mm':dz,'conflicts':hits})
outer=Part.makeCompound([base,lid]).BoundBox
assert max(abs(a-b) for a,b in zip([outer.XLength,outer.YLength,outer.ZLength],[86,54.7,4.9]))<1e-6
doc.recompute();target=OUT/'robiton-hook-candidate.FCStd';doc.saveAs(str(target))
App.closeDocument(doc.Name);doc=App.openDocument(str(target))
assert all(doc.getObject(n).Shape.isValid() for n in ['LowerShell','UpperShell','UnselectedBatteryVolume'])
r={'design_ready':False,'battery_selected':False,'case_xyz_mm':[86,54.7,4.9],'checks':checks,
    'nominal_conflicts':nominal_conflicts,'sampled_assembly_path':path,'path_conflict_pose_count':sum(bool(x['conflicts']) for x in path),
    'limits':['Sampled path only, not continuous swept-volume proof; alternative paths not excluded by failure',
        'Battery is an envelope with unresolved exact delivery, wiring, expansion and power/protection qualification',
        'No FDM tolerance/strength or RF qualification; current canonical CAD remains unchanged'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources},'artifact_sha256':{str(target.relative_to(ROOT)):sha(target)}}
(OUT/'hook-fit-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'nominal_conflicts':nominal_conflicts,'path_conflict_poses':r['path_conflict_pose_count'],
    'path_conflict_objects':sorted({h['object'] for x in path for h in x['conflicts']})},indent=2))
