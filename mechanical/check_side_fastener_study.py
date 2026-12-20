"""Reopen side-fastener CAD; compare intact broad skins to previous design."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/side-fastener-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
report_path=OUT/'side-fastener-check.json';data=json.loads(report_path.read_text())
fastener_path=OUT/'fastener-source.json';fastener=json.loads(fastener_path.read_text())
for name,h in fastener['snapshot_sha256'].items():assert sha(ROOT/name)==h,name
assert fastener['dimensions']['head_diameter_range_mm']==data['head_diameter_range_mm']
for name,h in {**data['source_sha256'],**data['artifact_sha256']}.items():assert sha(ROOT/name)==h,name
source=ROOT/'mechanical/mount-site-study/bottom-support-study.FCStd'
old=App.openDocument(str(source));new=App.openDocument(str(OUT/'side-fastener-study.FCStd'))
objs=[o for o in new.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
assert all(o.Shape.isValid() for o in objs)
panels=[]
for name,z in [('LowerShell',0.),('UpperShell',4.5)]:
 region=Part.makeBox(88,57,.4,App.Vector(-1,-55.7,z))
 a=old.getObject(name).Shape.common(region);b=new.getObject(name).Shape.common(region)
 removed=a.cut(b).Volume;added=b.cut(a).Volume
 assert removed<1e-7 and added<1e-7,(name,removed,added)
 panels.append({'object':name,'z_range_mm':[z,z+.4],'removed_volume_mm3':removed,'added_volume_mm3':added})
checks=0
for o in objs:
 if o.Name in ['LowerShell','UpperShell']:continue
 for name in ['LowerShell','UpperShell']:
  assert o.Shape.common(new.getObject(name).Shape).Volume<1e-7,(o.Name,name)
  checks+=1
assert checks==len(data['case_checks'])
card_path=ROOT/'mechanical/sd-card-access-study/access-coupon-check.json'
card=json.loads(card_path.read_text());card_checks=[]
for key in ['card_access_envelope_bbox_xyz_mm','withdrawal_sweep_bbox_xyz_mm']:
 x,y,z,X,Y,Z=card[key]
 envelope=Part.makeBox(X-x,Y-y,Z-z,App.Vector(x,-Y,z))
 for name in ['LowerShell','UpperShell']:
  hit=envelope.common(new.getObject(name).Shape).Volume
  assert hit<1e-7,(key,name,hit)
  card_checks.append({'envelope':key,'shell':name,'intersection_mm3':hit})
exports=[]
for stem,name in [('lower-side-screws-DRAFT','LowerShell'),('upper-side-screws-DRAFT','UpperShell')]:
 native=new.getObject(name).Shape
 step=Part.read(str(OUT/(stem+'.step')))
 mesh=Mesh.Mesh(str(OUT/(stem+'.stl')))
 assert step.isValid() and len(step.Solids)==1 and mesh.isSolid()
 assert abs(step.Volume-native.Volume)<1e-5
 a=native.BoundBox;b=mesh.BoundBox
 error=max(abs(getattr(a,n)-getattr(b,n)) for n in ['XMin','YMin','ZMin','XMax','YMax','ZMax'])
 assert error<1e-5
 exports.append({'object':name,'valid_step_solid':True,'closed_stl':True,'stl_bbox_error_mm':error})
# Read actual saved sections through each fastener axis. These are outlines
# from CAD solids, not an artist reconstruction or an exact screw STEP.
sections=[]
for frame in data['screw_placements']:
 ox,oy=frame['outside_face_origin_xy_mm'];ux,uy=frame['inward_axis_xy'];vx,vy=frame['transverse_axis_xy']
 def point(u,z):return App.Vector(ox+ux*u,oy+uy*u,z)
 face=Part.Face(Part.makePolygon([point(-1,0),point(6,0),point(6,4.9),point(-1,4.9),point(-1,0)]))
 lines=[]
 names=['LowerShell','UpperShell',frame['name']+'HorizontalScrew','DiagnosticPCB_WithNotch']
 for name in names:
  shape=new.getObject(name).Shape.section(face)
  for edge in shape.Edges:
   pts=edge.discretize(Deflection=.01)
   lines.append({'object':name,'u_z_mm':[[ux*(p.x-ox)+uy*(p.y-oy),p.z] for p in pts]})
 assert lines
 sections.append({'name':frame['name'],'outlines':lines})
(OUT/'saved-sections.json').write_text(json.dumps({'source':'reopened side-fastener-study.FCStd','sections':sections},separators=(',',':'))+'\n')
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/closed-case-study/artifact-manifest.json','mechanical/mount-site-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for name,h in d['files'].items():assert sha(ROOT/name)==h,name
 prior[rel]=len(d['files'])
r={'status':'SAVED_SIDE_FASTENER_CAD_AND_INTACT_PANELS_PASS','design_ready':False,'print_ready':False,
 'case_intersection_checks':checks,'wide_panel_boolean_comparison':panels,'exports':exports,
 'conditional_card_access_checks':card_checks,
 'previous_manifests_checked':prior,
 'scope':'Nominal saved geometry only; no thread strength, FDM tolerances or complete far-right retention proof',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),report_path,source,OUT/'side-fastener-study.FCStd',fastener_path,card_path]}}
(OUT/'saved-export-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r,indent=2))
