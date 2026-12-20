"""Reopen saved CAD/STL files and extract their actual tessellation for review."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part,Mesh
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/closed-case-study'
source=OUT/'assembly-check.json';data=json.loads(source.read_text())
for name,h in data['source_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
step=OUT/'whole-card-case-study.step';assert hashlib.sha256(step.read_bytes()).hexdigest()==data['step_sha256']
shape=Part.read(str(step));assert shape.isValid() and len(shape.Solids)==97
doc=App.openDocument(str(OUT/'whole-card-case-study.FCStd'))
objs=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull()]
assert len(objs)==96 and all(o.Shape.isValid() for o in objs)
by_name={o.Name:o for o in objs}
assert 'NativePCB_AsIs' not in by_name and 'DiagnosticPCB_WithNotch' in by_name
assert sum(len(o.Shape.Solids) for o in objs)==97
base=by_name['LowerShell'].Shape;lid=by_name['UpperShell'].Shape
assert base.common(lid).Volume<1e-8
mesh_reports=[]
for stem,name in [('lower-shell-DRAFT','LowerShell'),('upper-shell-DRAFT','UpperShell')]:
    mesh=Mesh.Mesh(str(OUT/(stem+'.stl')));b=mesh.BoundBox;n=by_name[name].Shape.BoundBox
    assert mesh.isSolid() and mesh.CountFacets>100
    delta=max(abs(a-c) for a,c in zip([b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],
                                      [n.XMin,n.YMin,n.ZMin,n.XMax,n.YMax,n.ZMax]))
    assert delta<.00001
    mesh_reports.append({'file':stem+'.stl','closed':True,'facets':mesh.CountFacets,'bbox_error_mm':delta})
# A full bottom skin is probed throughout the card, not only under USB.
bottom_points=0;top_points=0;functional_gaps=0
for x in range(1,86):
 for j in range(1,54):
    y=-float(j);v=App.Vector(x,y,.2)
    assert base.isInside(v,1e-7,True),(x,y,'bottom skin')
    bottom_points+=1
    top=App.Vector(x,y,4.7)
    in_button_hole=any((x-by_name[n].Shape.BoundBox.Center.x)**2+(y-by_name[n].Shape.BoundBox.Center.y)**2<2.2**2
                       for n in ['SW3PrintedPusher','SW4PrintedPusher','SW5PrintedPusher','SW6PrintedPusher','SW7PrintedPusher'])
    if not in_button_hole:
        assert lid.isInside(top,1e-7,True),(x,y,'top skin')
        top_points+=1
    else:functional_gaps+=1
scene=[]
for o in objs:
    verts,faces=o.Shape.tessellate(.10)
    category='reserve'
    if o.Name in ['LowerShell','UpperShell']:category='shell'
    elif o.Name.endswith('PrintedPusher'):category='pusher'
    elif o.Name=='DiagnosticPCB_WithNotch':category='pcb'
    elif o.Name=='NominalUSB4500':category='usb'
    elif o.Name=='UnselectedBatteryVolume':category='battery'
    scene.append({'name':o.Name,'category':category,
                  'vertices':[[p.x,p.y,p.z] for p in verts],'triangles':faces})
(OUT/'scene-mesh.json').write_text(json.dumps({'source':'reopened whole-card-case-study.FCStd','objects':scene},separators=(',',':'))+'\n')
App.closeDocument(doc.Name)
conflict=App.openDocument(str(OUT/'unchanged-board-usb-conflict.FCStd'))
hit=conflict.getObject('NativePCB_AsIs').Shape.common(conflict.getObject('NominalUSB4500').Shape).Volume
assert abs(hit-data['usb_intersection_native_as_is_mm3'])<1e-7
App.closeDocument(conflict.Name)
paths=[Path(__file__),source,step,OUT/'whole-card-case-study.FCStd',OUT/'unchanged-board-usb-conflict.FCStd',
       OUT/'lower-shell-DRAFT.stl',OUT/'upper-shell-DRAFT.stl']
r={'status':'SAVED_CAD_AND_DRAFT_MESH_RELOAD_PASS','design_ready':False,'print_ready':False,
   'fcstd_objects':len(objs),'step_solids':97,'stl':mesh_reports,'bottom_skin_grid_probes':bottom_points,
   'top_skin_grid_probes_excluding_functional_button_holes':top_points,'button_hole_grid_points_excluded':functional_gaps,
   'unchanged_board_usb_conflict_mm3':hit,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(OUT/'saved-export-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:r[k] for k in ['status','fcstd_objects','step_solids','stl','bottom_skin_grid_probes','top_skin_grid_probes_excluding_functional_button_holes']}))
