"""Reopen hook assembly; check skins, actual retention and battery envelope."""
from pathlib import Path
import hashlib,json,math
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/right-hook-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def V(x,y,z):return App.Vector(x,y,z)
source=OUT/'right-hook-check.json';r=json.loads(source.read_text())
for name,h in r['source_sha256'].items():assert sha(ROOT/name)==h,name
assert r['status']=='RIGID_HOOK_PATH_SCREEN_PASS' and not r['sampled_assembly_conflicts']
old_path=ROOT/'mechanical/side-fastener-study/side-fastener-study.FCStd'
new_path=OUT/'right-hook-study.FCStd'
old=App.openDocument(str(old_path));new=App.openDocument(str(new_path))
base=new.getObject('LowerShell').Shape;lid=new.getObject('UpperShell').Shape
assert base.isValid() and lid.isValid() and len(base.Solids)==len(lid.Solids)==1
assert old.getObject('LowerShell').Shape.cut(base).Volume<1e-7
assert base.common(lid).Volume<1e-7
panels=[]
for name,z in [('LowerShell',0.),('UpperShell',4.5)]:
 region=Part.makeBox(88,57,.4,V(-1,-55.7,z))
 a=old.getObject(name).Shape.common(region);b=new.getObject(name).Shape.common(region)
 removed=a.cut(b).Volume;added=b.cut(a).Volume
 assert max(removed,added)<1e-7,(name,removed,added)
 panels.append({'name':name,'z_range_mm':[z,z+.4],'removed_mm3':removed,'added_mm3':added})
closed_checks=0
for o in new.Objects:
 if not hasattr(o,'Shape') or o.Name in ['LowerShell','UpperShell']:continue
 for shell in [base,lid]:
  assert o.Shape.common(shell).Volume<1e-7,o.Name
  closed_checks+=1
card_path=ROOT/'mechanical/sd-card-access-study/access-coupon-check.json'
card=json.loads(card_path.read_text());card_checks=[]
for key in ['card_access_envelope_bbox_xyz_mm','withdrawal_sweep_bbox_xyz_mm']:
 x,y,z,X,Y,Z=card[key]
 envelope=Part.makeBox(X-x,Y-y,Z-z,V(x,-Y,z))
 for name,shell in [('base',base),('lid',lid)]:
  hit=envelope.common(shell).Volume;assert hit<1e-7,(key,name,hit)
  card_checks.append({'envelope':key,'shell':name,'intersection_mm3':hit})
exports=[]
for stem,s in [('lower-right-hooks-DRAFT',base),('upper-right-hooks-DRAFT',lid)]:
 step=Part.read(str(OUT/(stem+'.step')));mesh=Mesh.Mesh(str(OUT/(stem+'.stl')))
 assert step.isValid() and len(step.Solids)==1 and mesh.isSolid()
 assert abs(step.Volume-s.Volume)<1e-5
 error=max(abs(getattr(mesh.BoundBox,n)-getattr(s.BoundBox,n)) for n in ['XMin','YMin','ZMin','XMax','YMax','ZMax'])
 assert error<1e-5
 exports.append({'stem':stem,'valid_step_solid':True,'closed_stl':True,'stl_bbox_error_mm':error})
pack=new.getObject('UnselectedBatteryVolume').Shape;cx,cz=r['assembly_axis_x_z_mm']
phase_envelopes=[]
for index,p in enumerate(r['sampled_assembly_path']):
 if not phase_envelopes or phase_envelopes[-1]['phase']!=p['phase']:
  rows=[r['sampled_assembly_path'][index-1]] if index else []
  phase_envelopes.append({'phase':p['phase'],'rows':rows})
 phase_envelopes[-1]['rows'].append(p)
proof=[];native_retention=[]
for row in r['hooks']:
 x,y,z,X,Y,Z=row['root_bbox_mm'];root=Part.makeBox(X-x,Y-y,Z-z,V(x,y,z))
 y0=row['center_case_y_mm']-2.6
 toe=Part.Face(Part.makePolygon([V(x,y0,z) for x,z in row['toe_profile_x_z_mm']])).extrude(V(0,5.2,0))
 hook=root.fuse(toe);assert hook.cut(lid).Volume<1e-7
 x,y,z,X,Y,Z=row['keeper_bbox_mm'];keeper=Part.makeBox(X-x,Y-y,Z-z,V(x,y,z))
 assert keeper.cut(base).Volume<1e-7
 lifted=toe.copy();lifted.translate(V(0,0,.25));hit=lifted.common(base).Volume
 assert hit>.04;native_retention.append(hit)
 actual={(round(v.Point.x,6),round(v.Point.z,6)) for s in [root,toe] for v in s.Vertexes}
 assert actual=={(round(x,6),round(z,6)) for x,z in row['hook_xz_vertices_mm']}
 # Exact minimum of rotated X for polygon vertices. Angle/X envelopes are
 # evaluated phase by phase, including each preceding endpoint. Additive Z
 # translations do not change X. This covers the continuous path for THESE
 # HOOKS versus pack X extent, not the whole moving lid versus all obstacles.
 candidates=[]
 for phase in phase_envelopes:
  lo=math.radians(min(p['angle_deg'] for p in phase['rows']))
  hi=math.radians(max(p['angle_deg'] for p in phase['rows']))
  dx=min(p['shift_x_mm'] for p in phase['rows'])
  for x,z in actual:
   a=x-cx;b=z-cz
   theta=(math.atan2(b,a)+math.pi)%(2*math.pi)
   angles=[lo,hi]
   if lo<=theta<=hi:angles.append(theta)
   for angle in angles:
    candidates.append((cx+a*math.cos(angle)+b*math.sin(angle)+dx,angle,dx,phase['phase']))
 xmin,angle,dx,phase=min(candidates);gap=xmin-pack.BoundBox.XMax
 assert gap>0
 probe=hook.copy();probe.rotate(V(cx,0,cz),V(0,1,0),math.degrees(angle));probe.translate(V(dx,0,0))
 assert abs(probe.BoundBox.XMin-xmin)<1e-6
 assert probe.distToShape(pack)[0]>=gap-1e-6
 proof.append({'center_y_mm':row['center_case_y_mm'],'conservative_hook_x_min_mm':xmin,
               'pack_x_max_mm':pack.BoundBox.XMax,'continuous_x_separation_lower_bound_mm':gap,
               'critical_envelope_angle_deg':math.degrees(angle),'critical_phase':phase,
               'critical_shift_x_mm':dx,'native_bbox_crosscheck_pass':True})
# Saved CAD section outlines in the closed, engaged and rotating poses.
sections=[];plane=Part.Face(Part.makePolygon([V(83,-13,0),V(88,-13,0),V(88,-13,7),V(83,-13,7),V(83,-13,0)]))
entry=[p for p in r['sampled_assembly_path'] if p['phase']=='enter_from_above'][-1]
rotation=[p for p in r['sampled_assembly_path'] if p['phase']=='rotate']
middle=rotation[len(rotation)//2]
view_poses=[('Closed',0.,0.,0.)]+[(name,p['angle_deg'],p['shift_x_mm'],p['lift_z_mm']) for name,p in [('Entry',entry),('Rotating',middle)]]
for name,angle,dx,dz in view_poses:
 moved=lid.copy();moved.rotate(V(cx,0,cz),V(0,1,0),angle);moved.translate(V(dx,0,dz))
 lines=[]
 for label,shape in [('base',base),('lid',moved),('pack',pack)]:
  for edge in shape.section(plane).Edges:
   lines.append({'object':label,'x_z_mm':[[p.x,p.z] for p in edge.discretize(Deflection=.01)]})
 sections.append({'name':name,'angle_deg':angle,'dx_mm':dx,'dz_mm':dz,'outlines':lines})
(OUT/'saved-sections.json').write_text(json.dumps({'sections':sections},separators=(',',':'))+'\n')
prior_path=ROOT/'mechanical/side-fastener-study/artifact-manifest.json'
prior=json.loads(prior_path.read_text())
for name,h in prior['files'].items():assert sha(ROOT/name)==h,name
paths=[Path(__file__),source,old_path,new_path,prior_path,card_path]
result={'status':'SAVED_HOOK_GEOMETRY_AND_CONTINUOUS_HOOK_PACK_X_SEPARATION_PASS',
 'design_ready':False,'print_ready':False,'case_checks':closed_checks,'panel_comparison':panels,
 'whole_lower_shell_removed_volume_mm3':old.getObject('LowerShell').Shape.cut(base).Volume,
 'exports':exports,'actual_toe_blocking_volumes_at_0p25_lift_mm3':native_retention,
 'conditional_card_access_checks':card_checks,
 'continuous_hook_pack_x_separation':proof,'continuous_whole_lid_path_certified':False,
 'scope':'Continuous separation proof covers only the two hook solids and stated pack X extent; whole lid path remains sampled and mechanical strength unqualified',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in paths}}
(OUT/'saved-export-check.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
