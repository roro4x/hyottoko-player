"""Read saved CAD/STEP/STL, verify actual export solids and extract real sections."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part,Mesh

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/alps-actuator-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'assembly-check.json').read_text())
for rel,h in r['source_sha256'].items():assert sha(ROOT/rel)==h,rel
e=json.loads((ROOT/'mechanical/reports/build_alps_actuator_study.execution.json').read_text())
assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical/build_alps_actuator_study.py')
doc=App.openDocument(str(OUT/'alps-actuator-study.FCStd'))
objs=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()];assert len(objs)==121
exports=[]
for stem,name in [('lower-eight-supports-DRAFT','LowerShell'),('upper-guides-DRAFT','UpperShell'),('button-guided-DRAFT','SW3PrintedPusher')]:
 native=doc.getObject(name).Shape;s=Part.read(str(OUT/(stem+'.step')));m=Mesh.Mesh(str(OUT/(stem+'.stl')))
 assert s.isValid() and len(s.Solids)==1 and m.isSolid()
 assert abs(s.Volume-native.Volume)<1e-5
 error=max(abs(getattr(native.BoundBox,k)-getattr(m.BoundBox,k)) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax'])
 # Curved pusher extrema need not be STL vertices; compare with the declared0.03mm tessellation deflection.
 assert error<.03001,(name,error)
 exports.append({'object':name,'step_volume_error_mm3':abs(s.Volume-native.Volume),'stl_bbox_error_mm':error})
for c in r['nominal_intersection_checks']:
 a,b=doc.getObject(c['a']),doc.getObject(c['b']);v=a.Shape.common(b.Shape).Volume
 assert abs(v-c['intersection_mm3'])<1e-6
 if not c['inherited_PCM12_full_courtyard_peg_proxy']:assert v<1e-7
for key in ['continuous_press_plus_lateral_disk_checks','continuous_new_guide_removal_checks','sampled_whole_lid_removal_checks']:
 assert r[key] and all(v['intersection_mm3']<1e-7 for v in r[key])
# Section through SW5 axis, evaluated from saved native shapes at three states.
V=App.Vector
plane=Part.Face(Part.makePolygon([V(22.6,-54.7,0),V(22.6,-44,0),V(22.6,-44,4.9),V(22.6,-54.7,4.9),V(22.6,-54.7,0)]))
sections=[]
for title,travel in [('Upper stop / free gap',None),('Resting on stem',0.),('Stem travel0.40mm',.4)]:
 rows=[]
 for name in ['LowerShell','UpperShell','NativeALPSRC_PCB','SW5ALPSBodyEnvelope','SW5NominalActuator','SW5PrintedPusher','ButtonBareMaskPatch3']:
  s=doc.getObject(name).Shape.copy()
  if name=='SW5PrintedPusher' and travel is not None:s.translate(V(0,0,-r['nominal_pusher_lost_motion_mm']-travel))
  if name=='SW5NominalActuator' and travel:
   s=s.common(Part.makeBox(10,10,4.09468-travel,V(17.6,-54.5,0)))
  for edge in s.section(plane).Edges:
   rows.append({'object':name,'y_z_mm':[[p.y,p.z] for p in edge.discretize(Deflection=.008)]})
 sections.append({'title':title,'lines':rows})
(OUT/'saved-sections.json').write_text(json.dumps({'sections':sections},separators=(',',':'))+'\n')
artifacts=[OUT/'alps-actuator-study.FCStd',OUT/'scene-mesh.json',OUT/'saved-sections.json',
           *OUT.glob('*-DRAFT.step'),*OUT.glob('*-DRAFT.stl')]
report={'status':'REOPENED_ALPS_ASSEMBLY_AND_EXPORTS_PASS','design_ready':False,'print_ready':False,
 'repeated_nominal_checks':len(r['nominal_intersection_checks']),'exports':exports,
 'continuous_press_checks':len(r['continuous_press_plus_lateral_disk_checks']),
 'continuous_new_guide_removal_checks':len(r['continuous_new_guide_removal_checks']),
 'sampled_whole_lid_removal_checks':len(r['sampled_whole_lid_removal_checks']),
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'assembly-check.json']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in artifacts}}
(OUT/'saved-export-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
