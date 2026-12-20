"""Native graph, schematic fields and exported instance paths for the consolidated draft."""
from pathlib import Path
import hashlib,json,collections
import pcbnew as k
from sexp import loads,child,children,dumps
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/integrated-draft';NAME='hyottoko-player-draft'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=json.loads((OUT/'consolidation-check.json').read_text())
for rel,h in {**report['source_sha256'],**report['artifact_sha256']}.items():assert sha(ROOT/rel)==h,rel
net=loads((OUT/(NAME+'.net')).read_text());comps={child(c,'ref')[1]:c for c in children(child(net,'components'),'comp')};expected={}
for n in children(child(net,'nets'),'net'):
 for p in children(n,'node'):expected[child(p,'ref')[1],child(p,'pin')[1]]=child(n,'name')[1]
board=k.LoadBoard(str(OUT/(NAME+'.kicad_pcb')));board.BuildConnectivity();conn=board.GetConnectivity()
fps={f.GetReference():f for f in board.GetFootprints()};assert set(fps)==set(comps) and len(fps)==96
groups=collections.defaultdict(list);parity=0;mounting=0
for ref,fp in fps.items():
 c=comps[ref];path=child(child(c,'sheetpath'),'tstamps')[1]+child(c,'tstamps')[1]
 assert fp.GetPath().AsString()==path,(ref,fp.GetPath().AsString(),path)
 assert fp.GetValue()==child(c,'value')[1]
 assert fp.GetFPID().GetUniStringLibId()==child(c,'footprint')[1]
 fields={f.GetName():f.GetText() for f in fp.GetFields()}
 for v in children(child(c,'fields'),'field'):
  key=child(v,'name')[1]
  if key!='Footprint':assert fields[key]==(str(v[-1]) if len(v)>2 else ''),(ref,key)
 for p in fp.Pads():
  if not p.GetNumber():continue
  key=ref,p.GetNumber()
  if key not in expected:
   assert key==('J2','MP') and not p.GetNetname();mounting+=1;continue
  assert p.GetNetname()==expected[key],key;parity+=1
  if p.GetNetname() and not p.GetNetname().startswith('unconnected-'):groups[p.GetNetname()].append(p)
assert parity==336 and mounting==2 and len(groups)==55 and sum(map(len,groups.values()))==310
def traverse(start):
 todo=[start];seen=set()
 while todo:
  obj=todo.pop();u=obj.m_Uuid.AsString()
  if u in seen:continue
  seen.add(u);todo.extend(conn.GetConnectedItems(obj))
 return seen
for name,pads in groups.items():
 seen=traverse(pads[0]);assert all(p.m_Uuid.AsString() in seen for p in pads),name
 assert all(t.m_Uuid.AsString() in seen for t in board.GetTracks() if t.GetNetname()==name),name
 assert all(p.GetNetname()==name for fp in fps.values() for p in fp.Pads() if p.m_Uuid.AsString() in seen)
assert len(list(board.GetTracks()))==1208
drc=json.loads((OUT/'drc-schematic-parity.json').read_text());erc=json.loads((OUT/'erc.json').read_text())
assert not drc['schematic_parity'] and not drc['unconnected_items']
assert len(drc['violations'])==2 and all(x['type']=='silk_edge_clearance' and x['severity']=='warning' for x in drc['violations'])
assert all(not s.get('violations') for s in erc['sheets'])
result={'status':'NATIVE_DRC_SCHEMATIC_PARITY_FIELDS_UUID_GRAPH_PASS','design_ready':False,'print_ready':False,
 'footprints':96,'complete_nets':55,'active_physical_pads':310,'numbered_pad_net_matches':336,'unnetted_mechanical_pads':2,
 'tracks_vias':1208,'linked_instance_paths':96,'native_schematic_parity_issues':0,'drc_errors':0,'drc_warnings':2,'erc_violations':0,
 'GUI_update_roundtrip_qualified':False,'limits':['No manufacture release: USB edge-copper process, battery, power, RF and mechanics remain open',
 'Native CLI parity plus UUID/netlist comparisons do not demonstrate all GUI update workflows'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'consolidation-check.json',OUT/(NAME+'.net'),OUT/(NAME+'.kicad_pcb'),OUT/'drc-schematic-parity.json',OUT/'erc.json']}}
(OUT/'native-check.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
