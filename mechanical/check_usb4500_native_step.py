"""Compare actual KiCad board-body export with independently built CAD coupon."""
import FreeCAD as App,Part,json,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
native=ROOT/'hardware/blocks/usb/milling-study/native-board.step'
reference=ROOT/'mechanical/reports/usb4500-milling/rounded-r050.step'
layered_path=ROOT/'hardware/blocks/usb/milling-study/native-layered.step'
def bbox(s):
 b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
n=Part.read(str(native));ref=Part.read(str(reference))
print('RAW_NATIVE',json.dumps({'bbox':bbox(n),'valid':n.isValid(),'solids':len(n.Solids),'volume':n.Volume}),flush=True)
assert n.isValid() and len(n.Solids)==1
board=max(ref.Solids,key=lambda s:s.Volume)
# KiCad board-only exports dielectric core rather than full nominal thickness.
# Rotate X for XY parity only; this does not establish copper mounting Z.
n.rotate(App.Vector(0,0,0),App.Vector(1,0,0),180)
print('TRANSFORMED',json.dumps({'bbox':bbox(n),'reference_bbox':bbox(board)}),flush=True)
probe=Part.makeBox(30,20,.1,App.Vector(-15,-9,-.4))
ns=n.common(probe);rs=board.common(probe)
delta=ns.cut(rs).Volume+rs.cut(ns).Volume
report={'status':'UNVERIFIED','scope':'Board-body STEP comparison only; no copper/solder/complete enclosure',
 'native_bbox_mm':bbox(n),'reference_bbox_mm':bbox(board),'midplane_slice_symmetric_difference_mm3':delta,
 'comparison_slice_z_mm':[-.4,-.3],
 'native_core_height_mm':n.BoundBox.ZLength,'reference_nominal_stack_mm':board.BoundBox.ZLength,
 'z_parity_proven':False,
 'native_valid':n.isValid(),'native_solids':len(n.Solids),
 'transform':'KiCad board-only STEP at user-origin20x14.85mm, followed by X rotation180deg',
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),native,reference,layered_path]}}
layered=Part.read(str(layered_path));assert layered.isValid()
groups=Counter((round(s.BoundBox.ZMin,6),round(s.BoundBox.ZMax,6)) for s in layered.Solids)
report['layered_export']={'bbox_raw_mm':bbox(layered),'valid':layered.isValid(),'solids':len(layered.Solids),
 'solid_z_groups':[{'z_min_mm':a,'z_max_mm':b,'count':n} for (a,b),n in sorted(groups.items())],
 'export_flags':['--no-components','--include-pads','--include-soldermask','--no-extra-pad-thickness']}
print('LAYERED',json.dumps(report['layered_export']),flush=True)
assert max(abs(bbox(n)[i]-bbox(board)[i]) for i in [0,1,3,4])<1e-5
assert delta<1e-4
report['status']='NOMINAL_XY_SECTION_PARITY_PASS'
top=max((f for f in n.Faces if isinstance(f.Surface,Part.Plane) and abs(f.CenterOfMass.z)<1e-6),key=lambda f:f.Area)
report['native_xy_wires_mm']=[[[p.x,p.y] for p in w.discretize(Deflection=.005)] for w in top.Wires]
(ROOT/'mechanical/reports/usb4500-milling/native-parity.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='native_xy_wires_mm'}),flush=True)
