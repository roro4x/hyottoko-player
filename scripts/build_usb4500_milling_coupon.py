"""Original GCT lands plus a simple R0.5 U contour: diagnostic only."""
from pathlib import Path
import json,hashlib,math
import pcbnew as k
from sexp import loads,dumps,child
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/milling-study'
LIB=OUT/'libraries/HyottokoUSB.pretty';LIB.mkdir(parents=True,exist_ok=True)
original=ROOT/'hardware/rev-c/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod'
f=loads(original.read_text());name='USB_C_GCT_USB4500_R050_EDGE_COPPER_DRAFT';f[1]=name
child(f,'descr')[1]='Original GCT A1 contact lands and slots; own R0.5 diagnostic U-cut. COPPER TO CUT EDGE. NOT FOR FABRICATION'
child(f,'property')[2]='REF**'
g=math.sqrt(.125)
for a,b in [((-4.62,6.75),(-4.62,1.05)),((-4.12,.55),(4.12,.55)),((4.62,1.05),(4.62,6.75))]:
 f.append(loads(f'(fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width .05) (type default)) (layer "Edge.Cuts"))'))
for a,mid,b in [((-4.62,1.05),(-4.12-g,1.05-g),(-4.12,.55)),((4.12,.55),(4.12+g,1.05-g),(4.62,1.05))]:
 f.append(loads(f'(fp_arc (start {a[0]} {a[1]}) (mid {mid[0]} {mid[1]}) (end {b[0]} {b[1]}) (stroke (width .05) (type default)) (layer "Edge.Cuts"))'))
path=LIB/(name+'.kicad_mod');path.write_text(dumps(f)+'\n')
def xy(p):return k.VECTOR2I(k.FromMM(p[0]),k.FromMM(p[1]))
board=k.BOARD();board.GetDesignSettings().SetBoardThickness(k.FromMM(.8))
fp=k.FootprintLoad(str(LIB),name);assert fp
fp.SetReference('J1');fp.SetFPID(k.LIB_ID('HyottokoUSB',name));fp.SetPosition(xy((20,14.85)));board.Add(fp)
fp.Reference().SetVisible(False);fp.Value().SetVisible(False)
nets={}
for p in fp.Pads():
 n=p.GetNumber()
 net='GND' if n in ['SH','A1','B12','A12','B1'] else 'VBUS' if n in ['A4','B9','A9','B4'] else 'CONTACT_'+n
 if net not in nets:nets[net]=k.NETINFO_ITEM(board,net,len(nets)+1);board.Add(nets[net])
 p.SetNet(nets[net])
for a,b in [((8,7),(32,7)),((32,7),(32,21.6)),((32,21.6),(24.62,21.6)),((15.38,21.6),(8,21.6)),((8,21.6),(8,7))]:
 s=k.PCB_SHAPE(board);s.SetLayer(k.Edge_Cuts);s.SetWidth(k.FromMM(.05));s.SetShape(k.SHAPE_T_SEGMENT);s.SetStart(xy(a));s.SetEnd(xy(b));board.Add(s)
target=OUT/'usb4500-r050.kicad_pcb';k.SaveBoard(str(target),board)
reloaded=k.LoadBoard(str(target));assert len(list(reloaded.GetFootprints()))==1
assert len(list(next(iter(reloaded.GetFootprints())).Pads()))==20
(OUT/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "HyottokoUSB")(type "KiCad")(uri "${KIPRJMOD}/libraries/HyottokoUSB.pretty")(options "")(descr "Diagnostic only")))\n')
report={'status':'DIAGNOSTIC_EDGE_COPPER_PROFILE','design_ready':False,
 'corner_radius_mm':.5,'contact_row_shift_mm':0,'board_thickness_mm':.8,
 'intentional_contact_edge_clearance_mm':0,'standard_fab_profile_qualified':False,
 'pads':20,'plated_slots':4,'logical_contact_numbers':16,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),original]},
 'outputs_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,target]}}
(OUT/'geometry.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
