"""OEM SMD lands retained, edge copper explicit; manufacturing approval absent."""
from pathlib import Path
import hashlib,json
from sexp import loads,dumps,child,children
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/oem-edge-usb-study';FOLDER=OUT/'oem-edge';FOLDER.mkdir(parents=True,exist_ok=True)
SRC=ROOT/'hardware/native-usb-cut-study/oem-row/hyottoko-usb-cut.kicad_pcb'
ROUTED=ROOT/'hardware/native-usb-cut-study/clearance-row/hyottoko-usb-cut.kicad_pcb'
META=ROOT/'hardware/native-usb-cut-study/native-variant-input.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
meta=json.loads(META.read_text());change_ids=set(meta['variants'][1]['changed_track_via_uuids']);assert len(change_ids)==9
original_hash=sha(SRC);route_hash=sha(ROUTED);tree=loads(SRC.read_text());other=loads(ROUTED.read_text())
routes={child(x,'uuid')[1]:x for x in other if isinstance(x,list) and x and x[0] in ['segment','via']}
for i,node in enumerate(tree):
 if isinstance(node,list) and node and node[0] in ['segment','via'] and child(node,'uuid')[1] in change_ids:tree[i]=routes[child(node,'uuid')[1]]
# No pad modification. Source footprint remains the GCT-drawing implementation.
board_path=FOLDER/'hyottoko-usb-cut.kicad_pcb';board_path.write_text(dumps(tree)+'\n')
board_path.with_suffix('.kicad_pro').write_text(json.dumps({'board':{'design_settings':{'rules':{'min_copper_edge_clearance':.5}}}},indent=2)+'\n')
board_path.with_suffix('.kicad_dru').write_text('''(version 1)
# OEM SMD lands intentionally reach U-cut edge. All other copper retains0.5mm.
# Process exception requires explicit factory approval; NOT a fabrication release.
# KiCad native grid allowance1nm permits exact boundary contact; separate audit
# requires zero nominal outside-copper area. This is NOT a milling tolerance.
# No severity-ignore, no generic board-wide zero-clearance rule.
(rule "USB4500 OEM edge copper - PROCESS APPROVAL REQUIRED"
 (condition "A.Type == 'Pad' && A.Pad_Type == 'SMD' && A.memberOfFootprint('J1')")
 (constraint edge_clearance (min -0.000001mm)))
''')
(FOLDER/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/../../rev-c/libraries/Hyottoko.pretty") (options "") (descr "Original custom footprint source")))\n')
b=k.LoadBoard(str(board_path));k.ZONE_FILLER(b).Fill(b.Zones());k.SaveBoard(str(board_path),b)
assert sha(SRC)==original_hash and sha(ROUTED)==route_hash
variant={'name':'oem-edge','board':str(board_path.relative_to(ROOT)),'contact_row_shift_away_from_cut_mm':0,
 'nominal_contact_copper_to_flat_cut_mm':0,'changed_pad_objects':[],'tracks_and_via_uuids_unchanged':True,
 'changed_track_via_uuids':sorted(change_ids),'footprints':len(list(b.GetFootprints())),
 'track_via_objects':len(list(b.GetTracks())),'global_edge_rule_mm':.5,'j1_smd_edge_rule_mm':0,'native_touch_allowance_mm':-0.000001,
 'design_ready':False,'main_source_modified':False,'board_sha256':sha(board_path)}
r={'status':'OEM_LANDS_EDGE_COPPER_PROCESS_EXCEPTION_CANDIDATE','design_ready':False,'fabrication_ready':False,
 'factory_exception_approved':False,'authoritative_source_board_modified':False,'variants':[variant],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC,ROUTED,META]},
 'limits':['Zero nominal contact-to-edge gap is intentional and requires a qualified edge process',
 'AISLER public response concernsUSB4505 and is not approval of thisUSB4500 design or delivery toRussia',
 'AISLER current full rules are not met by this existing board; no AISLER stackup conversion performed',
 'Existing component/profile/placement tolerance chain remains open']}
(OUT/'native-variant-input.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'changed_pads':0,'changed_routing_objects':len(change_ids)},indent=2))
