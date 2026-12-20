"""Check actual J5 pose, inserted-card reference and top-side access reserve.
Run with KiCad Python. Reference card geometry is not a vendor maximum.
"""
from pathlib import Path
import json,hashlib,math
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'docs/research/sources/controls-z-and-card-access.json'
data=json.loads(source.read_text());sd=data['DM3D-SF']
board_path=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
board=k.LoadBoard(str(board_path));fps={f.GetReference():f for f in board.GetFootprints()}
fp=fps['J5'];assert fp.GetFPID().GetLibItemName()=='microSD_HC_Hirose_DM3D-SF'
def mm(x):return round(k.ToMM(x),6)
position=[mm(fp.GetPosition().x),mm(fp.GetPosition().y)]
angle=-fp.GetOrientationDegrees();assert abs(angle-90)<1e-6
def transform(x,y):
 a=math.radians(angle);return [position[0]+math.cos(a)*x-math.sin(a)*y,
  position[1]+math.sin(a)*x+math.cos(a)*y]
def bbox(points):return [min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]
local=sd['card_fab_local_bounds_xy_mm']
card=bbox([transform(x,y) for x in [local[0],local[2]] for y in [local[1],local[3]]])
allowance=sd['card_allowance_xy_mm_each'];reserved=[card[0]-allowance,card[1]-allowance,card[2]+allowance,card[3]+allowance]
assert reserved[0]>=0 and reserved[1]>=0 and reserved[2]<=86 and reserved[3]<=54.7,reserved
library=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Connector_Card.pretty/microSD_HC_Hirose_DM3D-SF.kicad_mod')
native=k.FootprintLoad(str(library.parent),library.stem)
# Confirm the bundled F.Fab contains the card-tip reference used in the map.
assert any(g.GetLayer()==k.F_Fab and hasattr(g,'GetStart') and
 abs(mm(g.GetStart().y)-10.075)<1e-6 and abs(mm(g.GetEnd().y)-10.075)<1e-6
 for g in native.GraphicalItems())
packing_path=ROOT/'hardware/layout-study/packing-report.json'
packing=json.loads(packing_path.read_text())
assert packing['board_sha256']==hashlib.sha256(board_path.read_bytes()).hexdigest()
def overlap(a,b):return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]
blocked=[]
for ref,layout in packing['layout'].items():
 if ref=='J5':continue
 if ref in packing['backside_unpopulated_testpads']:
  pads=list(fps[ref].Pads());assert pads and all(p.IsOnLayer(k.B_Cu) and not p.IsOnLayer(k.F_Cu) for p in pads)
  continue
 if overlap(layout['bbox_mm'],reserved):blocked.append(ref)
assert not blocked,blocked
zones=[z for z in board.Zones() if z.GetIsRuleArea() and z.GetLayerSet().Contains(k.F_Cu)
 and z.GetDoNotAllowPads() and z.GetDoNotAllowTracks() and z.GetDoNotAllowVias() and z.GetDoNotAllowZoneFills()]
assert any(abs(mm(z.GetBoundingBox().GetRight())-4.725)<1e-4 for z in zones)
paths=[Path(__file__),source,board_path,packing_path,library,ROOT/'scripts/build_pcb_placement_study.py']
for d in data['documents']:
 p=ROOT/d['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==d['sha256'];paths.append(p)
report={'status':'INSERTED_CARD_REFERENCE_AND_TOP_ACCESS_PASS','design_ready':False,
 'j5_origin_mm':position,'math_rotation_deg':angle,'inserted_card_reference_bbox_xy_mm':card,
 'inserted_card_reserved_bbox_xy_mm':reserved,'card_xy_allowance_mm_each':allowance,
 'allowance_is_manufacturer_tolerance':False,'previous_x8p4_reference_card_tip_x_mm':8.4-local[3],
 'backside_unpopulated_testpads':packing['backside_unpopulated_testpads'],
 'top_components_overlapping_card_reserve':blocked,
 'card_access_reservation_xy_mm':packing['card_access_reservation_xy_mm'],
 'withdrawal_scenario_mm':20.,'withdrawn_card_reserved_bbox_xy_mm':[reserved[0]-20,reserved[1],reserved[2]-20,reserved[3]],
 'limits':['Reference card length/width and additional0.2mm are not qualified maximum dimensions',
 'Exact slot/card mating height, insertion forces, nail/finger access and case opening not qualified',
 'Courtyard exclusion is not complete maximum-body or 3D collision proof',
 'Native keepout only protects top pads/tracks/vias/fills in defined access region; complete PCB routing unfinished'],
 'source_sha256':{str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(ROOT/'hardware/layout-study/sd-card-access-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','inserted_card_reference_bbox_xy_mm','inserted_card_reserved_bbox_xy_mm','backside_unpopulated_testpads','design_ready']},indent=2))
