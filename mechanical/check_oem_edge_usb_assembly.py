"""Real native PCB exports in the closed case, plus actual tail/land overlap."""
from pathlib import Path
import hashlib,json
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/oem-edge-usb-study'
CASE=ROOT/'mechanical/five-screw-case-study/five-screw-study.FCStd'
USB=ROOT/'mechanical/components/usb4500-reference/USB4500-03-0-A_REVA.step'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def V(x,y,z=0):return App.Vector(x,y,z)
def bounds(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
native=json.loads((OUT/'native-copper-check.json').read_text())
for rel,h in native['source_sha256'].items():assert sha(ROOT/rel)==h,rel
raw=Part.read(str(USB));m=App.Matrix();m.A11=-1;m.A12=0;m.A13=0;m.A14=40.8
m.A21=0;m.A22=0;m.A23=1;m.A24=-1.75
m.A31=0;m.A32=1;m.A33=0;m.A34=1.52
usb=raw.copy();usb.transformShape(m)
contacts=[]
for i,f in enumerate(raw.Faces):
 if not isinstance(f.Surface,Part.Plane):continue
 b=f.BoundBox;n=f.normalAt(0,0)
 if abs(n.y+1)<1e-6 and abs(f.CenterOfMass.y)<1e-6 and b.ZMin<-7.1 and b.ZMax<-6.49:
  s=f.copy();s.transformShape(m);contacts.append((i,s))
assert len(contacts)==16
results=[];artifact_paths=[]
for variant in native['variants']:
 folder=OUT/variant['name'];board=Part.read(str(folder/'board-native.step'))
 assert board.isValid() and len(board.Solids)==1
 board.translate(V(0,0,1.52-(board.BoundBox.ZMax+.035)))
 hit=board.common(usb).Volume;assert hit<1e-7,(variant['name'],hit)
 doc=App.openDocument(str(CASE));old=doc.getObject('DiagnosticPCB_WithNotch').Shape.copy()
 diff=[board.cut(old).Volume,old.cut(board).Volume]
 # Native KiCad export now owns the board geometry; no extra diagnostic cut.
 doc.removeObject('DiagnosticPCB_WithNotch')
 o=doc.addObject('PartDesign::Feature','NativePCB_WithUSBCut');o.Shape=board;o.Label='Native routed variant PCB body with real Edge.Cuts; qualification OPEN'
 checks=[]
 for obj in doc.Objects:
  if not hasattr(obj,'Shape') or obj.Shape.isNull() or obj.Name=='NativePCB_WithUSBCut':continue
  v=board.common(obj.Shape).Volume;previous=old.common(obj.Shape).Volume
  peg_proxy=obj.Name in ['SW1Envelope',*[f'SW{i}Envelope' for i in range(3,8)]]
  if peg_proxy:assert abs(v-previous)<1e-6,(obj.Name,v,previous)
  else:assert v<1e-7,(obj.Name,v)
  checks.append({'object':obj.Name,'intersection_mm3':v,'previous_diagnostic_intersection_mm3':previous,'is_inherited_full_courtyard_peg_depth_proxy':peg_proxy})
 patches=[]
 for pad in variant['j1_smd_pads']:
  x,y,X,Y=pad['bbox_kicad_xy_mm'];patches.append(Part.makePlane(X-x,Y-y,V(x,-Y,1.52)))
 union=patches[0]
 for p in patches[1:]:union=union.fuse(p)
 overlaps=[]
 for index,f in contacts:
  area=f.common(union).Area
  overlaps.append({'source_face':index,'tail_bbox_mm':bounds(f),'tail_area_mm2':f.Area,'native_land_overlap_area_mm2':area,'fraction':area/f.Area})
 assert all(x['native_land_overlap_area_mm2']>0 for x in overlaps)
 # Save board + connector preview tessellation and native land rectangles.
 scene=[]
 for name,s in [('NativePCB_WithUSBCut',board),('NominalUSB4500',usb)]:
  vs,fs=s.tessellate(.035);scene.append({'name':name,'vertices':[[p.x,p.y,p.z] for p in vs],'faces':fs})
 scene_path=folder/'usb-mesh.json';scene_path.write_text(json.dumps(scene,separators=(',',':')))
 doc.recompute();target=folder/'native-pcb-case.FCStd';doc.saveAs(str(target));App.closeDocument(doc.Name)
 saved=App.openDocument(str(target));assert saved.getObject('NativePCB_WithUSBCut').Shape.isValid()
 assert saved.getObject('DiagnosticPCB_WithNotch') is None
 assert saved.getObject('NativePCB_WithUSBCut').Shape.common(saved.getObject('NominalUSB4500').Shape).Volume<1e-7
 App.closeDocument(saved.Name)
 results.append({'name':variant['name'],'native_board_valid':True,'native_board_solids':1,
 'native_board_bbox_mm':bounds(board),'nominal_usb_intersection_mm3':hit,
 'board_diff_from_previous_diagnostic_added_removed_mm3':diff,'assembly_checks':checks,
 'contact_overlap_actual_native_lands':overlaps,'min_tail_overlap_area_fraction':min(x['fraction'] for x in overlaps),
 'pin_identity_or_solder_strength_proven':False})
 artifact_paths += [target,scene_path,folder/'board-native.step']
report={'status':'NATIVE_USB_CUT_CLOSED_CASE_NOMINAL_FIT_PASS','design_ready':False,'fabrication_ready':False,
 'main_source_board_modified':False,'variants':results,
 'limits':['Actual nominal CAD only, not maximum manufacturer bodies or manufacturing/placement tolerances',
 'OEM lands retained; edge copper requires factory process approval, overlap area is not a solder-joint acceptance criterion',
 'Six existing switch envelopes reserve peg depth under entire courtyard and overlap both native and previous diagnostic PCB; exact pegs/body models not represented',
 'Battery and complete mechanical/electrical qualifications remain open'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CASE,USB,OUT/'native-copper-check.json']},
 'artifact_sha256':{str(p.relative_to(ROOT)):sha(p) for p in artifact_paths}}
(OUT/'native-assembly-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'overlap_fractions':[{'name':r['name'],'min_fraction':r['min_tail_overlap_area_fraction']} for r in results]},indent=2))
