"""Insert five real series resistors and split GPIO/switch nets in a native candidate PCB."""
from pathlib import Path
import copy,hashlib,json,shutil,uuid
import pcbnew as k
from sexp import loads,dumps,children,child,Atom as A

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-rc-study';OUT.mkdir(exist_ok=True)
SRC=ROOT/'hardware/alps-button-study/hyottoko-alps.kicad_pcb';DEST=OUT/'hyottoko-alps-rc.kicad_pcb'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
tree=loads(SRC.read_text());moved=[]
# Move complete local GPIO branch columns, preserving all original junctions.
for node in tree:
 if not isinstance(node,list) or not node or node[0] not in ['segment','via']:continue
 net=child(node,'net')[1];setting={'KEY_VOL_DOWN_N':(28.1,27.9,47.4),'KEY_VOL_UP_N':(36.6,36.4,47.8)}.get(net)
 if not setting:continue
 changed=False
 for name in ['start','end','at']:
  p=child(node,name)
  if p and abs(float(p[1])-setting[0])<1e-8 and float(p[2])>=setting[2]:p[1]=A(str(setting[1]));changed=True
 if changed:moved.append(child(node,'uuid')[1])
channels=[('SW3','R32','KEY_PREV_N',9.85,49.5,180,(3.6,47.4)),
          ('SW4','R33','KEY_NEXT_N',18.35,49.5,180,(12.1,47.4)),
          ('SW5','R34','KEY_PLAY_N',26.85,49.5,180,(20.6,46.1)),
          ('SW6','R35','KEY_VOL_DOWN_N',35.35,49.5,180,(27.9,48.75)),
          ('SW7','R36','KEY_VOL_UP_N',43.0,46.8,0,(36.4,48.75))]
base=k.LoadBoard(str(SRC));template=next(f for f in base.GetFootprints() if f.GetReference()=='R19')
FPDIR='/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Resistor_SMD.pretty'
proto=k.FootprintLoad(FPDIR,'R_0402_1005Metric');assert proto is not None
helper=k.BOARD();manifest=[];removed=[]
for sw,ref,net,x,y,angle,origin in channels:
 f=k.Cast_to_FOOTPRINT(proto.Duplicate(False));f.SetReference(ref);f.SetValue('330');f.SetPosition(k.VECTOR2I(k.FromMM(x),k.FromMM(y)));f.SetOrientationDegrees(angle)
 helper.Add(f)
 manifest.append({'switch':sw,'resistor':ref,'gpio_net':net,'switch_net':net.replace('_N','_SW_N'),
                  'centre_mm':[x,y],'angle_deg':angle,'source_point_mm':list(origin),
                  'pads_world_mm':{p.GetNumber():list(k.ToMM(p.GetPosition())) for p in f.Pads()}})
helper_path=OUT/'resistor-placement.kicad_pcb';k.SaveBoard(str(helper_path),helper)
helper_tree=loads(helper_path.read_text())
resistors=children(helper_tree,'footprint')
for f in resistors:
 f[1]='Resistor_SMD:R_0402_1005Metric'
 props={p[1]:p for p in children(f,'property')};ref=props['Reference'][2];rec=next(m for m in manifest if m['resistor']==ref)
 if ref=='R36':child(props['Reference'],'effects').append(loads('(hide yes)'))
 f.append([A('property'),'MPN','RC0402FR-07330RL',[A('at'),A('0'),A('0'),A('0')],loads('(effects (font (size 1 1)) (hide yes))')])
 for p in children(f,'pad'):
  name=rec['gpio_net'] if p[1]=='1' else rec['switch_net'];p.append([A('net'),name])
 tree.append(f)
for rec in manifest:
 net=rec['gpio_net'];sw_net=rec['switch_net'];fp=next(f for f in children(tree,'footprint') if next(p for p in children(f,'property') if p[1]=='Reference')[2]==rec['switch'])
 ox,oy=map(float,child(fp,'at')[1:3]);rec['switch_origin_mm']=[ox,oy]
 for p in children(fp,'pad'):
  if p[1] in ['1','2']:child(p,'net')[1:]=[sw_net]
 # Remove only source switch fanout on F.Cu, including complete old bridge.
 for node in list(children(tree,'segment')):
  if child(node,'net')[1]!=net or child(node,'layer')[1]!='F.Cu':continue
  a=list(map(float,child(node,'start')[1:]));b=list(map(float,child(node,'end')[1:]))
  if min(a[0],b[0])>=ox-3.3 and max(a[0],b[0])<=ox+2.6 and max(a[1],b[1])>=47.4:
   removed.append(child(node,'uuid')[1]);tree.remove(node)
removed_vias=[]
for node in list(children(tree,'via')):
 if child(node,'net')[1]=='KEY_VOL_DOWN_N' and tuple(map(float,child(node,'at')[1:3]))==(27.9,48.75):
  removed_vias.append(child(node,'uuid')[1]);tree.remove(node)
assert len(removed_vias)==1
counter=0
def route(net,pts,layer='F.Cu'):
 global counter
 for p,q in zip(pts,pts[1:]):
  if p==q:continue
  counter+=1;u=str(uuid.uuid5(uuid.NAMESPACE_URL,f'hyottoko/alps-rc/route/{counter}'))
  tree.append(loads(f'(segment (start {p[0]} {p[1]}) (end {q[0]} {q[1]}) (width 0.2) (layer "{layer}") (net "{net}") (uuid "{u}"))'))
def via(net,p):
 tree.append(loads(f'(via (at {p[0]} {p[1]}) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net "{net}") (uuid "{uuid.uuid5(uuid.NAMESPACE_URL,net+str(p))}"))'))
for rec in manifest:
 net,sw=rec['gpio_net'],rec['switch_net'];ox,oy=rec['switch_origin_mm'];p1=rec['pads_world_mm']['1'];p2=rec['pads_world_mm']['2'];origin=rec['source_point_mm']
 left=(ox-2.075,oy-1.075);right=(ox+2.075,oy-1.075)
 route(sw,[left,(left[0],48.0),(right[0],48.0),right])
 if rec['resistor']=='R35':
  v=(35.7,50.5);route(net,[(27.9,50.5),v],'In2.Cu');via(net,v);route(net,[v,p1])
 elif rec['resistor']=='R36':
  route(net,[origin,(origin[0],46.8),p1]);route(sw,[p2,(p2[0],48.425),right]);continue
 else:
  route(net,[origin,(origin[0],47.4),(p1[0],47.4),p1])
 route(sw,[p2,(ox+3.2,p2[1]),(ox+3.2,48.425),right])
DEST.write_text(dumps(tree)+'\n')
for ext in ['.kicad_pro','.kicad_dru']:shutil.copyfile(SRC.with_suffix(ext),DEST.with_suffix(ext))
(OUT/'fp-lib-table').write_text('(fp_lib_table (version 7) (lib (name "HyottokoAlps") (type "KiCad") (uri "${KIPRJMOD}/../alps-button-study/HyottokoAlps.pretty") (options "") (descr "ALPS candidate")) (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/../rev-c/libraries/Hyottoko.pretty") (options "") (descr "Source footprints")))\n')
b=k.LoadBoard(str(DEST));k.ZONE_FILLER(b).Fill(b.Zones());k.SaveBoard(str(DEST),b)
report={'design_ready':False,'board':str(DEST.relative_to(ROOT)),'board_sha256':sha(DEST),'channels':manifest,
 'removed_FCu_switch_fanout_segments':removed,'removed_dangling_vias':removed_vias,
 'moved_GPIO_route_objects':moved,'new_resistor_MPN':'RC0402FR-07330RL',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [SRC,Path(__file__)]}}
(OUT/'variant-input.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'channels':len(manifest),'removed_segments':len(removed)},indent=2))
