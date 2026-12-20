"""Full native copper graph, resistor isolation and exported schematic/PCB parity."""
from pathlib import Path
import collections,hashlib,json
import pcbnew as k
from sexp import loads,children,child

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-rc-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=json.loads((OUT/'variant-input.json').read_text());path=ROOT/meta['board']
assert sha(path)==meta['board_sha256']
b=k.LoadBoard(str(path));b.BuildConnectivity();conn=b.GetConnectivity()
fps={f.GetReference():f for f in b.GetFootprints()};groups=collections.defaultdict(list)
def pad(ref,no):return next(p for p in fps[ref].Pads() if p.GetNumber()==no)
def traverse(obj):
 todo=[obj];seen=set()
 while todo:
  item=todo.pop();u=item.m_Uuid.AsString()
  if u in seen:continue
  seen.add(u);todo.extend(conn.GetConnectedItems(item))
 return seen
for f in fps.values():
 for p in f.Pads():
  if p.GetNumber() and p.GetNetname() and not p.GetNetname().startswith('unconnected-'):groups[p.GetNetname()].append(p)
graph=[]
for name,pads in sorted(groups.items()):
 seen=traverse(pads[0]);assert all(p.m_Uuid.AsString() in seen for p in pads),name
 ts=[t for t in b.GetTracks() if t.GetNetname()==name];assert all(t.m_Uuid.AsString() in seen for t in ts),name
 assert all(p.GetNetname()==name for f in fps.values() for p in f.Pads() if p.m_Uuid.AsString() in seen)
 graph.append({'net':name,'physical_pads':len(pads),'tracks_vias':len(ts)})
assert all(t.GetNetname() in groups for t in b.GetTracks())
assert len(groups)==55 and sum(map(len,groups.values()))==310 and len(fps)==96
isolation=[]
for i,rec in enumerate(meta['channels']):
 sw,ref,net,swn=rec['switch'],rec['resistor'],rec['gpio_net'],rec['switch_net']
 assert pad(ref,'1').GetNetname()==net and pad(ref,'2').GetNetname()==swn
 assert pad(sw,'1').GetNetname()==pad(sw,'2').GetNetname()==swn
 assert {(p.GetParentFootprint().GetReference(),p.GetNumber()) for p in groups[swn]}=={(sw,'1'),(sw,'2'),(ref,'2')}
 seen=traverse(pad(sw,'1'))
 assert pad(ref,'2').m_Uuid.AsString() in seen and pad(ref,'1').m_Uuid.AsString() not in seen
 assert pad('R'+str(19+i),'2').GetNetname()==net and pad('C'+str(13+i),'1').GetNetname()==net
 assert fps[ref].GetValue()=='330'
 isolation.append({'resistor':ref,'switch':sw,'no_copper_bypass':True})
netfile=OUT/'schematic/hyottoko-alps-rc.net';nt=loads(netfile.read_text());expected={}
for net in children(child(nt,'nets'),'net'):
 for n in children(net,'node'):expected[(child(n,'ref')[1],child(n,'pin')[1])]=child(net,'name')[1]
comps={child(c,'ref')[1]:c for c in children(child(nt,'components'),'comp')}
assert set(comps)==set(fps)
board_tree=loads(path.read_text());ids={next(p for p in children(f,'property') if p[1]=='Reference')[2]:f[1] for f in children(board_tree,'footprint')}
for ref,c in comps.items():assert child(c,'footprint')[1]==ids[ref],(ref,child(c,'footprint'),ids[ref])
parity=[];mounting=[]
for f in fps.values():
 for p in f.Pads():
  if not p.GetNumber():continue
  ref,no=f.GetReference(),p.GetNumber();key=(ref,no)
  if key not in expected:
   assert ref=='J2' and no=='MP' and not p.GetNetname();mounting.append([ref,no]);continue
  assert p.GetNetname()==expected[key],(key,p.GetNetname(),expected[key])
  parity.append({'ref':ref,'pad':no,'net':p.GetNetname()})
assert len(parity)==336 and len(mounting)==2
drc=json.loads((OUT/'drc.json').read_text());assert (OUT/'drc.json').stat().st_mtime>=path.stat().st_mtime
assert not drc['unconnected_items'] and len(drc['violations'])==2
assert all(v['severity']=='warning' and v['type']=='silk_edge_clearance' for v in drc['violations'])
erc=json.loads((OUT/'schematic/erc.json').read_text());assert all(not s.get('violations') for s in erc['sheets'])
uids=[]
def visit(x):
 if not isinstance(x,list) or not x:return
 if x[0]=='uuid':uids.append(x[1])
 for y in x:visit(y)
visit(board_tree);assert len(uids)==len(set(uids))
zone=next(z for z in b.Zones() if not z.GetIsRuleArea());fill=zone.GetFilledPolysList(k.In1_Cu)
ant=k.SHAPE_POLY_SET();ant.NewOutline()
for x,y in [(5.6,1.4),(18.8,1.4),(18.8,6.8),(5.6,6.8)]:ant.Append(k.FromMM(x),k.FromMM(y))
hit=k.SHAPE_POLY_SET(fill);hit.BooleanIntersection(ant);assert hit.Area()==0
report={'design_ready':False,'status':'FULL_NATIVE_GRAPH_AND_SCHEMATIC_PAD_NET_PARITY_PASS',
        'drc_errors':0,'drc_warnings':2,'unconnected':0,'erc_violations':0,
        'footprints':96,'complete_nets':55,'active_physical_pads':310,
        'tracks_vias':len(list(b.GetTracks())),'parity_numbered_physical_pads':336,
        'unnetted_mounting_pads':mounting,'footprint_ids_match_exported_schematic':True,
        'antenna_fill_intersection_mm2':0,'graph':graph,'series_isolation':isolation,
        'schematic_pad_net_parity':parity,
        'limits':['Semantic ref/pad/net/footprint parity; PCB-symbol instance UUID synchronization not claimed',
                  'No electrical, mechanical, RF, manufacturer edge process or fabrication release from ERC/DRC'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),path,netfile,OUT/'variant-input.json',OUT/'drc.json',OUT/'schematic/erc.json']}}
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','footprints','complete_nets','active_physical_pads','tracks_vias','parity_numbered_physical_pads','erc_violations','drc_errors']},indent=2))
