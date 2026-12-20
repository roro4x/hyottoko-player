"""Reopen candidate, export sections, and bound continuous battery clearance on the proposed path."""
from pathlib import Path
import json,hashlib,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/robiton-hook-candidate';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=OUT/'hook-fit-check.json';r=json.loads(meta.read_text())
for rel,h in r['artifact_sha256'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(OUT/'robiton-hook-candidate.FCStd'));V=App.Vector
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
assert all(o.Shape.isValid() for o in objects)
moving=Part.makeCompound([doc.getObject(n).Shape for n in ['UpperShell']+[f'SW{i}PrintedPusher' for i in range(3,8)]])
battery=doc.getObject('UnselectedBatteryVolume').Shape;bb=moving.BoundBox
radius=max(math.hypot(x-85.2,z-2.75) for x in [bb.XMin,bb.XMax] for z in [bb.ZMin,bb.ZMax])
samples=0;certified=[];unresolved=[]
def prove(a,b,depth=0):
    global samples
    angle=(a[0]+b[0])/2;dx=(a[1]+b[1])/2;dz=(a[2]+b[2])/2
    s=moving.copy();s.rotate(V(85.2,0,2.75),V(0,1,0),angle);s.translate(V(dx,0,dz))
    distance=s.distToShape(battery)[0];samples+=1
    bound=radius*math.radians(abs(a[0]-b[0]))/2+math.hypot(a[1]-b[1],a[2]-b[2])/2
    if distance>bound+1e-6:
        certified.append({'mid_angle_deg':angle,'distance_mm':distance,'motion_bound_mm':bound,'clearance_lower_bound_mm':distance-bound})
    elif depth<16:
        mid=(angle,dx,dz);prove(a,mid,depth+1);prove(mid,b,depth+1)
    else:unresolved.append({'a':a,'b':b,'distance_mm':distance,'bound_mm':bound})
poses=[(p['angle_deg'],p['dx_mm'],p['dz_mm']) for p in r['sampled_assembly_path']]
for a,b in zip(poses,poses[1:]):prove(a,b)
sections=[]
names=['LowerShell','UpperShell','UnselectedBatteryVolume']
for label,normal,offset,coordinates in [('Top at Z2.75',V(0,0,1),2.75,['x','y']),('Right hook at Y-13',V(0,1,0),-13.,['x','z'])]:
    lines=[]
    for name in names:
        for wire in doc.getObject(name).Shape.slice(normal,offset):
            for edge in wire.Edges:
                pts=edge.discretize(Deflection=.025)
                lines.append({'object':name,'points_mm':[[getattr(p,k) for k in coordinates] for p in pts]})
    sections.append({'name':label,'outlines':lines})
(OUT/'saved-sections.json').write_text(json.dumps({'sections':sections},indent=2)+'\n')
exports=[]
for name,stem in [('LowerShell','lower-hook-DRAFT'),('UpperShell','upper-hook-DRAFT')]:
    shape=doc.getObject(name).Shape
    for ext in ['step','stl']:
        p=OUT/(stem+'.'+ext)
        if ext=='step':shape.exportStep(str(p))
        else:Mesh.Mesh(shape.tessellate(.06)).write(str(p))
        exports.append(p)
    back=Part.read(str(OUT/(stem+'.step')))
    assert back.isValid() and len(back.Solids)==1
    assert abs(back.Volume-shape.Volume)<1e-5
    assert Mesh.Mesh(str(OUT/(stem+'.stl'))).isSolid()
report={'design_ready':False,'valid_saved_shape_count':len(objects),'battery_path_interval_count':len(poses)-1,
    'battery_path_distance_evaluations':samples,'certified_subinterval_count':len(certified),'unresolved':unresolved,
    'continuous_battery_clearance_proven_for_this_path':not unresolved,
    'minimum_certified_clearance_lower_bound_mm':min(x['clearance_lower_bound_mm'] for x in certified) if certified else None,
    'minimum_certified_midpoint_distance_mm':min(x['distance_mm'] for x in certified) if certified else None,
    'limits':['Bound uses rigid rotation radius and translation triangle inequality; OCCT distances in mm',
        'Only candidate battery envelope is continuously checked; other bodies retain sampled-path checks',
        'No battery wiring, expansion, full manufacturing tolerance, structural or RF qualification'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),meta,OUT/'robiton-hook-candidate.FCStd']},
    'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [OUT/'saved-sections.json',*exports]}}
(OUT/'saved-export-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['valid_saved_shape_count','battery_path_distance_evaluations','certified_subinterval_count','continuous_battery_clearance_proven_for_this_path','minimum_certified_clearance_lower_bound_mm']},indent=2))
