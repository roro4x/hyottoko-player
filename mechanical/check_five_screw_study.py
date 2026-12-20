"""Check the reopened conditional assembly and extract actual section edges."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/five-screw-case-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
data=json.loads((OUT/'five-screw-check.json').read_text())
for rel,h in {**data['source_sha256'],**data['artifact_sha256']}.items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(OUT/'five-screw-study.FCStd'))
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
assert len(objects)==data['object_count']
for c in data['case_and_new_body_checks']:
 assert doc.getObject(c['a']).Shape.common(doc.getObject(c['b']).Shape).Volume<1e-7,c
exports=[]
for stem,name in [('lower-five-screws-DRAFT','LowerShell'),('upper-five-screws-DRAFT','UpperShell')]:
 native=doc.getObject(name).Shape;s=Part.read(str(OUT/(stem+'.step')));mesh=Mesh.Mesh(str(OUT/(stem+'.stl')))
 assert s.isValid() and len(s.Solids)==1 and mesh.isSolid()
 assert abs(s.Volume-native.Volume)<1e-5
 error=max(abs(getattr(native.BoundBox,k)-getattr(mesh.BoundBox,k)) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax'])
 assert error<1e-5
 exports.append({'name':name,'step_volume_error_mm3':abs(s.Volume-native.Volume),'stl_bbox_error_mm':error})
sections=[]
for name,ox,oy,ux,uy in [('Front',48.7,0,0,-1),('RightFront',86,-14,-1,0),('RightRear',86,-41,-1,0)]:
 def point(u,z):return App.Vector(ox+ux*u,oy+uy*u,z)
 face=Part.Face(Part.makePolygon([point(-.5,0),point(7,0),point(7,4.9),point(-.5,4.9),point(-.5,0)]))
 lines=[]
 for o in objects:
  if o.Name not in ['LowerShell','UpperShell','DiagnosticPCB_WithNotch','UnselectedBatteryVolume',name+'HorizontalScrew']:continue
  for e in o.Shape.section(face).Edges:
   lines.append({'object':o.Name,'u_z_mm':[[ux*(p.x-ox)+uy*(p.y-oy),p.z] for p in e.discretize(Deflection=.01)]})
 sections.append({'name':name,'outlines':lines})
(OUT/'saved-sections.json').write_text(json.dumps({'sections':sections},separators=(',',':'))+'\n')
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/side-fastener-study/artifact-manifest.json','mechanical/right-hook-study/artifact-manifest.json','mechanical/retention-analysis/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
r={'status':'REOPENED_FIVE_SCREW_ASSEMBLY_PASS','print_ready':False,'design_ready':False,
 'repeated_intersection_checks':len(data['case_and_new_body_checks']),'exports':exports,'prior_manifests_checked':prior,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'five-screw-check.json',OUT/'five-screw-study.FCStd']},
 'artifact_sha256':{'mechanical/five-screw-case-study/saved-sections.json':sha(OUT/'saved-sections.json')}}
(OUT/'saved-export-check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
