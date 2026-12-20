"""Audit actual native connectivity, OEM pads and source-preserving candidate changes."""
from pathlib import Path
import collections, hashlib, itertools, json
import pcbnew as k
from sexp import loads, children, child

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-button-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=json.loads((OUT/'variant-input.json').read_text())
for name,digest in meta['source_sha256'].items():assert sha(ROOT/name)==digest,name
path=ROOT/meta['board'];assert sha(path)==meta['board_sha256']
b=k.LoadBoard(str(path));b.BuildConnectivity();conn=b.GetConnectivity()
src=ROOT/'hardware/oem-edge-usb-study/oem-edge/hyottoko-usb-cut.kicad_pcb'
old=k.LoadBoard(str(src))
changed={'SW3','SW4','SW5','SW6','SW7'}
def sig(p):
 return (p.GetNumber(),p.GetNetname(),p.GetPosition().x,p.GetPosition().y,
         p.GetSize().x,p.GetSize().y,p.GetDrillSize().x,p.GetDrillSize().y,p.GetAttribute())
oldfp={f.GetReference():f for f in old.GetFootprints()}
positions={'1':(-2.075,-1.075),'2':(2.075,-1.075),'3':(-2.075,1.075),'4':(2.075,1.075)}
for f in b.GetFootprints():
 ref=f.GetReference()
 if ref not in changed:
  assert sorted(sig(p) for p in f.Pads())==sorted(sig(p) for p in oldfp[ref].Pads()),ref
 else:
  assert f.GetValue()=='SKRPACE010' and len(list(f.Pads()))==4
  x,y=k.ToMM(f.GetPosition());pairs={}
  for p in f.Pads():
   dx,dy=positions[p.GetNumber()];px,py=k.ToMM(p.GetPosition());w,h=k.ToMM(p.GetSize())
   assert abs(px-x-dx)<1e-8 and abs(py-y-dy)<1e-8
   assert abs(w-1.05)<1e-8 and abs(h-.65)<1e-8
   assert p.GetAttribute()==k.PAD_ATTRIB_SMD
   pairs[p.GetNumber()]=p.GetNetname()
  assert pairs['1']==pairs['2'] and pairs['1'].startswith('KEY_')
  assert pairs['3']==pairs['4']=='GND'
def tracks(board):
 return {t.m_Uuid.AsString():(t.GetStart().x,t.GetStart().y,t.GetEnd().x,t.GetEnd().y,
           t.GetLayer(),t.GetWidth(k.F_Cu) if t.Type()==k.PCB_VIA_T else t.GetWidth(),
           t.GetNetname(),t.Type(),t.GetDrillValue() if t.Type()==k.PCB_VIA_T else None) for t in board.GetTracks()}
before,after=tracks(old),tracks(b)
assert all(after[u]==v for u,v in before.items())
assert len(set(after)-set(before))==20
groups=collections.defaultdict(list)
for f in b.GetFootprints():
 for p in f.Pads():
  if p.GetNumber() and p.GetNetname() and not p.GetNetname().startswith('unconnected-'):
   groups[p.GetNetname()].append(p)
graph=[]
for net,pads in sorted(groups.items()):
 todo=[pads[0]];seen=set()
 while todo:
  obj=todo.pop();u=obj.m_Uuid.AsString()
  if u in seen:continue
  seen.add(u);todo.extend(conn.GetConnectedItems(obj))
 assert all(p.m_Uuid.AsString() in seen for p in pads),net
 copper=[t for t in b.GetTracks() if t.GetNetname()==net]
 assert all(t.m_Uuid.AsString() in seen for t in copper),('isolated route',net)
 assert all(p.GetNetname()==net for f in b.GetFootprints() for p in f.Pads() if p.m_Uuid.AsString() in seen)
 graph.append({'net':net,'physical_pads':len(pads),'tracks_vias':len(copper)})
assert all(t.GetNetname() in groups for t in b.GetTracks())
assert len(groups)==50 and sum(len(p) for p in groups.values())==300
drc=json.loads((OUT/'drc.json').read_text())
assert (OUT/'drc.json').stat().st_mtime>=path.stat().st_mtime
assert drc['source']==path.name and not drc['unconnected_items']
assert len(drc['violations'])==2
assert all(v['severity']=='warning' and v['type']=='silk_edge_clearance' for v in drc['violations'])
# Original copper objects and board outline must remain identical; filled zone may change at removed holes.
t1,t2=loads(src.read_text()),loads(path.read_text())
edge=lambda t:sorted(json.dumps(x) for x in t if isinstance(x,list) and x and x[0].startswith('gr_') and child(x,'layer') and child(x,'layer')[1]=='Edge.Cuts')
assert edge(t1)==edge(t2)
zone=next(z for z in b.Zones() if not z.GetIsRuleArea());fill=zone.GetFilledPolysList(k.In1_Cu)
ant=k.SHAPE_POLY_SET();ant.NewOutline()
for x,y in [(5.6,1.4),(18.8,1.4),(18.8,6.8),(5.6,6.8)]:ant.Append(k.FromMM(x),k.FromMM(y))
hit=k.SHAPE_POLY_SET(fill);hit.BooleanIntersection(ant);assert hit.Area()==0
# DC and passive current-limiter proposal, NOT implemented in this board.
dc=[v/(10000*(1+e)+rc) for v,e,rc in itertools.product([3.,3.6],[-.0201,.0201],[0,.5])]
options=[]
for rs in [100,330]:
 peak=3.6/(rs*(1-.0201)) # Ideal initial capacitor voltage, series resistor only: upper bound with passive parasitics.
 vlo=3.6*(rs*(1+.0201)+.5)/(10000*(1-.0201)+rs*(1+.0201)+.5)
 options.append({'series_ohm':rs,'initial_capacitor_discharge_bound_mA':peak*1000,
                 'steady_input_low_max_V':vlo,
                 'nominal_press_RC_us':(10000*rs/(10000+rs))*.01,
                 'added_in_candidate_board':False})
assert min(dc)>.00001
report={'design_ready':False,'replacement_adopted_in_main':False,
        'status':'OEM_TOP_BUTTON_PAD_VARIANT_NATIVE_GRAPH_PASS',
        'changed_footprints':sorted(changed),'removed_NPTH_holes':10,
        'drc_errors':0,'drc_warnings':2,'unconnected':0,
        'complete_nets':50,'active_physical_pads':300,'tracks_vias':len(after),
        'original_tracks_vias_unchanged':True,'added_tail_segments':20,
        'other_footprint_pad_geometry_unchanged':True,'board_outline_unchanged':True,
        'antenna_fill_intersection_mm2':hit.Area()/1e12,'graph':graph,
        'electrical_screen':{'supply_scenario_V':[3.,3.6],'resistor_scenario_fraction':.0201,
           'steady_10k_contact_current_mA':[min(dc)*1000,max(dc)*1000],
           'OEM_min_current_uA':10,'dc_minimum_current_met_in_scenario':True,
           'existing_capacitance_nF':10,'maximum_capacitor_energy_nJ_at_3p6V':.5*10e-9*3.6**2*1e9,
           'present_unlimited_peak_qualified':False,'series_resistor_options':options,
           'limits':'Passive RC screen only; current maximum is not a qualified capacitive switching rating. No contact arc, bounce or EMC model.'},
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),path,OUT/'drc.json',OUT/'variant-input.json']}}
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({key:report[key] for key in ['status','drc_errors','drc_warnings','unconnected','complete_nets','active_physical_pads','tracks_vias']},indent=2))
