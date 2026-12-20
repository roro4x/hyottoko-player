"""Reopen final solids/meshes, verify CAD and export native sections and module bounds."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part,Mesh

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'assembly-check.json').read_text())
for rel,h in {**r['source_sha256'],**r['artifact_sha256']}.items():assert sha(ROOT/rel)==h,rel
e=json.loads((ROOT/'mechanical/reports/build_pcb_spring_retention.execution.json').read_text())
assert e['success'] and e['source_sha256']==sha(ROOT/'mechanical/build_pcb_spring_retention.py')
doc=App.openDocument(str(OUT/'pcb-spring-retention.FCStd'));objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
assert len(objects)==126
exports=[]
for stem,name in [('lower-locators-pockets-DRAFT','LowerShell'),('upper-spring-retention-DRAFT','UpperShell')]:
 s=Part.read(str(OUT/(stem+'.step')));native=doc.getObject(name).Shape;mesh=Mesh.Mesh(str(OUT/(stem+'.stl')))
 assert s.isValid() and len(s.Solids)==1 and mesh.isSolid()
 assert abs(s.Volume-native.Volume)<1e-5
 error=max(abs(getattr(mesh.BoundBox,k)-getattr(native.BoundBox,k)) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax'])
 assert error<.03001
 exports.append({'object':name,'STEP_volume_error_mm3':abs(s.Volume-native.Volume),'STL_bbox_error_mm':error})
local=Part.read(str(OUT/'local-spring-reference.step'));assert local.isValid() and len(local.Solids)==1 and local.Volume>0
assert len(r['new_body_checks'])==875 and all(v['intersection_mm3']<1e-7 for v in r['new_body_checks'])
assert len(r['continuous_spring_removal_checks'])==575 and all(v['intersection_mm3']<1e-7 for v in r['continuous_spring_removal_checks'])
assert r['PCB_FCu_z_mm']==1.39468 and r['bottom_support_top_z_mm']==.6
assert abs(r['nominal_pusher_lost_motion_mm']-.30532)<1e-8
for key in ['shifted_PCB_case_checks','continuous_updated_actuation_checks']:
 assert r[key] and all(v['intersection_mm3']<1e-7 for v in r[key])
V=App.Vector
sections=[]
for label,axis,coord,span in [('Rear spring',0,9.85,[-54.7,-51.5]),('Front spring',0,31.,[-3.,0.])]:
 plane=Part.Face(Part.makePolygon([V(coord,span[0],0),V(coord,span[1],0),V(coord,span[1],4.9),V(coord,span[0],4.9),V(coord,span[0],0)]))
 lines=[]
 for name in ['LowerShell','UpperShell','NativeALPSRC_PCB','UpperContactBareMaskPatch1' if label.startswith('Rear') else 'FrontContactBareMaskPatch']:
  s=doc.getObject(name).Shape
  for edge in s.section(plane).Edges:
   lines.append({'object':name,'y_z_mm':[[p.y,p.z] for p in edge.discretize(Deflection=.005)]})
 sections.append({'label':label,'lines':lines})
(OUT/'saved-sections.json').write_text(json.dumps({'sections':sections},separators=(',',':')))
b=doc.getObject('U1Envelope').Shape.BoundBox
module={'bbox_CAD_xyz_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],
        'bbox_kicad_xy_mm':[b.XMin,-b.YMax,b.XMax,-b.YMin],
        'nominal_roof_z_mm':4.5,'nominal_module_roof_gap_mm':4.5-b.ZMax}
(OUT/'module-bounds.json').write_text(json.dumps(module,indent=2)+'\n')
report={'status':'REOPENED_RETENTION_CAD_AND_EXPORTS_PASS','design_ready':False,'print_ready':False,
        'object_count':126,'exports':exports,'new_body_checks':875,'continuous_new_spring_removal_checks':575,
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'assembly-check.json']},
        'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [OUT/'pcb-spring-retention.FCStd',OUT/'saved-sections.json',OUT/'module-bounds.json',
             *OUT.glob('*-DRAFT.step'),*OUT.glob('*-DRAFT.stl')]}}
(OUT/'saved-export-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':report['status'],'exports':exports},indent=2))
