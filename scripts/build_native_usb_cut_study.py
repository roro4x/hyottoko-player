"""Native routed-PCB variants with a real U-cut; no fabrication qualification."""
from pathlib import Path
import hashlib,json,math
from sexp import loads,dumps,child,children
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/native-usb-cut-study';OUT.mkdir(exist_ok=True)
SRC=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def xy(p):return k.VECTOR2I(k.FromMM(p[0]),k.FromMM(p[1]))
def pad_state(b):return {p.m_Uuid.AsString():{'ref':f.GetReference(),'number':p.GetNumber(),'position':list(k.ToMM(p.GetPosition())),
 'size':list(k.ToMM(p.GetSize())),'net':p.GetNetname()} for f in b.GetFootprints() for p in f.Pads()}
original_hash=sha(SRC);original=k.LoadBoard(str(SRC));before=pad_state(original)
tracks={t.m_Uuid.AsString() for t in original.GetTracks()}
variants=[]
for name,shift in [('oem-row',0.),('clearance-row',.2)]:
 folder=OUT/name;folder.mkdir(exist_ok=True)
 tree=loads(SRC.read_text())
 tree[:]=[node for node in tree if not (isinstance(node,list) and node and str(node[0]) in ['gr_line','gr_arc'] and child(node,'layer') and child(node,'layer')[1]=='Edge.Cuts')]
 def line(a,c):
  tree.append(loads(f'(gr_line (start {a[0]} {a[1]}) (end {c[0]} {c[1]}) (stroke (width0.05) (type default)) (layer "Edge.Cuts"))'.replace('width0.05','width 0.05')))
 def arc(a,m,c):
  tree.append(loads(f'(gr_arc (start {a[0]} {a[1]}) (mid {m[0]} {m[1]}) (end {c[0]} {c[1]}) (stroke (width 0.05) (type default)) (layer "Edge.Cuts"))'))
 outline=[(1.2,6.5),(19.4,6.5),(19.4,1.2),(35.68,1.2),(35.68,7.95)]
 for a,c in zip(outline,outline[1:]):line(a,c)
 g=.5/math.sqrt(2)
 arc((35.68,7.95),(36.18-g,7.95+g),(36.18,8.45))
 line((36.18,8.45),(44.42,8.45))
 arc((44.42,8.45),(44.42+g,7.95+g),(44.92,7.95))
 outline=[(44.92,7.95),(44.92,1.2),(47.3,1.2),(47.3,53.5),(1.2,53.5),(1.2,6.5)]
 for a,c in zip(outline,outline[1:]):line(a,c)
 fp=next(f for f in children(tree,'footprint') if any(p[1]=='Reference' and p[2]=='J1' for p in children(f,'property')))
 moved=[]
 for p in children(fp,'pad'):
  if p[2]=='smd':
   child(p,'at')[2]=float(child(p,'at')[2])-shift
   moved.append(p[1])
 assert len(moved)==16
 route_changes=[]
 if shift:
  # Move only the six front fanout starts with the SMD row, preserving
  # their rear endpoints and widths; move one VBUS via and both attached ends.
  j1_centres={(round(v['position'][0],6),round(v['position'][1],6)) for v in before.values() if v['ref']=='J1' and v['number']!='SH'}
  for item in [*children(tree,'segment'),*children(tree,'via')]:
   changed=False
   for key in (['start','end'] if item[0]=='segment' else ['at']):
    pt=child(item,key);coord=(round(float(pt[1]),6),round(float(pt[2]),6))
    if item[0]=='segment' and child(item,'layer')[1]=='F.Cu' and coord in j1_centres:
     pt[2]=float(pt[2])+shift;changed=True
    if coord==(40.75,10.2):pt[2]=10.4;changed=True
   if changed:route_changes.append(child(item,'uuid')[1])
  assert len(route_changes)==9,route_changes
  fp[1]='HyottokoUSB:USB4500_ROW_OFFSET_0p2_ENGINEERING'
  lib=folder/'libraries/HyottokoUSB.pretty';lib.mkdir(parents=True,exist_ok=True)
  f=loads((ROOT/'hardware/rev-c/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod').read_text())
  f[1]='USB4500_ROW_OFFSET_0p2_ENGINEERING'
  child(f,'descr')[1]='Engineering row offset0.2mm away from opening; not GCT recommended landpattern. Solder/tolerance qualification OPEN.'
  for p in children(f,'pad'):
   if p[2]=='smd':child(p,'at')[2]=float(child(p,'at')[2])-shift
  (lib/(f[1]+'.kicad_mod')).write_text(dumps(f)+'\n')
 (folder/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/../../rev-c/libraries/Hyottoko.pretty") (options "") (descr "Source custom footprints"))'+ (' (lib (name "HyottokoUSB") (type "KiCad") (uri "${KIPRJMOD}/libraries/HyottokoUSB.pretty") (options "") (descr "Engineering candidate"))' if shift else '') + ')\n')
 path=folder/'hyottoko-usb-cut.kicad_pcb';path.write_text(dumps(tree)+'\n')
 b=k.LoadBoard(str(path))
 # Explicit minimum remains0.5mm globally. Only shifted connector SMD pads
 # use0.2mm, matching the cited routed-edge capability; no ignored severity.
 project={'board':{'design_settings':{'rules':{'min_copper_edge_clearance':.5}}}}
 path.with_suffix('.kicad_pro').write_text(json.dumps(project,indent=2)+'\n')
 if shift:
  path.with_suffix('.kicad_dru').write_text('''(version 1)
# Engineering variant, not GCT recommended land pattern or fabrication release.
# Only J1 SMD contacts use routed-edge0.2mm; all other objects retain0.5mm.
(rule "J1 SMD routed-edge engineering candidate"
 (condition "A.Type == 'Pad' && A.Pad_Type == 'SMD' && A.memberOfFootprint('J1')")
 (constraint edge_clearance (min 0.2mm)))
''')
 k.ZONE_FILLER(b).Fill(b.Zones());k.SaveBoard(str(path),b)
 saved=k.LoadBoard(str(path));after=pad_state(saved);assert before.keys()==after.keys()
 changes=[]
 for uid,old in before.items():
  new=after[uid]
  assert old['ref']==new['ref'] and old['number']==new['number'] and old['net']==new['net'] and old['size']==new['size']
  d=[new['position'][i]-old['position'][i] for i in [0,1]]
  expected=[0,shift] if old['ref']=='J1' and old['number']!='SH' else [0,0]
  assert max(abs(a-c) for a,c in zip(d,expected))<1e-6,(old,d,expected)
  if max(abs(x) for x in d)>1e-7:changes.append({'ref':old['ref'],'number':old['number'],'delta_xy_mm':d})
 assert {t.m_Uuid.AsString() for t in saved.GetTracks()}==tracks
 variants.append({'name':name,'board':str(path.relative_to(ROOT)),'contact_row_shift_away_from_cut_mm':shift,
 'nominal_contact_copper_to_flat_cut_mm':shift,'changed_pad_objects':changes,'tracks_and_via_uuids_unchanged':True,'changed_track_via_uuids':route_changes,
 'footprints':len(list(saved.GetFootprints())),'track_via_objects':len(list(saved.GetTracks())),
 'global_edge_rule_mm':.5,'j1_smd_edge_rule_mm':.2 if shift else .5,
 'design_ready':False,'main_source_modified':False,'board_sha256':sha(path)})
assert sha(SRC)==original_hash
r={'status':'TWO_NATIVE_ROUTED_USB_CUT_VARIANTS_SAVED','design_ready':False,'fabrication_ready':False,
 'authoritative_source_board_modified':False,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC]},
 'variants':variants,'cut_corner_radius_mm':.5,'cut_xy_bbox_mm':[35.68,1.2,44.92,8.45],
 'copper_edge_rule_source':'https://jlcpcb.com/capabilities/pcb-capabilities/',
 'limits':['Shifted land row is not manufacturer recommended geometry','Positive nominal solder overlap is not solder-joint qualification',
 'Profile/body/placement tolerance chain remains open','No selected fabricator or approved panel/stackup process']}
(OUT/'native-variant-input.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'variants':[{k:v[k] for k in ['name','footprints','track_via_objects','nominal_contact_copper_to_flat_cut_mm']} for v in variants]},indent=2))
