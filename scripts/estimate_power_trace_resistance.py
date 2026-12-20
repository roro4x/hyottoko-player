"""Estimate forward copper DC resistance from saved track/via geometry.
Run with KiCad Python. No plane return, contact, semiconductor or thermal model.
"""
from pathlib import Path
import json,hashlib,math,heapq,itertools,collections
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1]
pcb=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb';board=k.LoadBoard(str(pcb))
stack_path=ROOT/'hardware/stackup-study/stackup.json';stack=json.loads(stack_path.read_text())
layers=list(board.GetEnabledLayers().CuStack());layer_names={i:board.GetLayerName(i) for i in layers}
thickness={i:next(p['thickness_mm'] for p in stack['layers'] if p['name']==name) for i,name in layer_names.items()}
rho20=1.724e-5 # ohm mm, engineering nominal copper at20C, not material certification
alpha=.00393;plating=.020 # engineering barrel plating assumption, not fab guarantee
def point(v):return (round(k.ToMM(v.x),6),round(k.ToMM(v.y),6))
parts={f.GetReference():f for f in board.GetFootprints()}
def pad(ref,num):return next(p for p in parts[ref].Pads() if p.GetNumber()==num)
cases=[('USB_INPUT','VBUS',('J1','A4'),('U2','13')),
 ('BATTERY_FORWARD','VBAT_PROTECTED',('J2','1'),('U2','2')),
 ('SYSTEM_FORWARD','VSYS',('U2','11'),('U3','5')),
 ('3V3_MODULE_FORWARD','+3V3',('U3','1'),('U1','3')),
 ('3V3_SD_FORWARD','+3V3',('U3','1'),('J5','4')),
 ('SD_LOCAL_CAP_FEED','+3V3',('C12','1'),('J5','4'))]
outputs=[]
for name,net,source,target in cases:
 tracks=[t for t in board.GetTracks() if t.GetNetname()==net and t.Type()!=k.PCB_VIA_T]
 vias=[v for v in board.GetTracks() if v.GetNetname()==net and v.Type()==k.PCB_VIA_T]
 nodes={layer:set() for layer in layers};edges=collections.defaultdict(list)
 for t in tracks:nodes[t.GetLayer()].update([point(t.GetStart()),point(t.GetEnd())])
 for via in vias:
  for layer in layers:nodes[layer].add(point(via.GetPosition()))
 for f in parts.values():
  for p in f.Pads():
   if p.GetNetname()==net:
    for layer in layers:
     if p.IsOnLayer(layer):nodes[layer].add(point(p.GetPosition()))
 def add(a,b,resistance,info):
  edges[a].append((b,resistance,info));edges[b].append((a,resistance,info))
 for t in tracks:
  a=point(t.GetStart());b=point(t.GetEnd());layer=t.GetLayer();dx=b[0]-a[0];dy=b[1]-a[1];length=math.hypot(dx,dy)
  assert length>0
  projected=[]
  for q in nodes[layer]:
   u=((q[0]-a[0])*dx+(q[1]-a[1])*dy)/(length*length)
   if -1e-7<=u<=1+1e-7 and math.hypot(q[0]-a[0]-u*dx,q[1]-a[1]-u*dy)<2e-6:projected.append((u,q))
  projected.sort();width=k.ToMM(t.GetWidth())
  for (_,u),(_,v) in zip(projected,projected[1:]):
   segment=math.dist(u,v)
   if segment<1e-7:continue
   resistance=rho20*segment/(width*thickness[layer])
   add((u,layer),(v,layer),resistance,{'kind':'track','layer':layer_names[layer],
    'length_mm':segment,'width_mm':width,'copper_mm':thickness[layer],'r20_ohm':resistance})
 for via in vias:
  q=point(via.GetPosition());drill=k.ToMM(via.GetDrillValue())
  area=math.pi*((drill/2+plating)**2-(drill/2)**2)
  # Apply the whole nominal barrel even for a partial layer transition:
  # deliberately conservative only within the stated plating/thickness model.
  resistance=rho20*stack['copper_and_dielectric_sum_mm']/area
  for a,b in itertools.combinations(layers,2):
   add((q,a),(q,b),resistance,{'kind':'via','xy_mm':q,'drill_mm':drill,'r20_ohm':resistance})
 src=pad(*source);dst=pad(*target);assert src.GetNetname()==dst.GetNetname()==net
 start=(point(src.GetPosition()),k.F_Cu);end=(point(dst.GetPosition()),k.F_Cu)
 distances={start:0.};previous={};pending=[(0.,start)]
 while pending:
  cost,node=heapq.heappop(pending)
  if cost!=distances[node]:continue
  if node==end:break
  for other,value,info in edges[node]:
   candidate=cost+value
   if candidate<distances.get(other,math.inf):
    distances[other]=candidate;previous[other]=(node,info);heapq.heappush(pending,(candidate,other))
 assert end in distances,('No geometric path for',name)
 path=[];node=end
 while node!=start:node,info=previous[node];path.append(info)
 path.reverse();r20=distances[end];r85=r20*(1+alpha*65)
 outputs.append({'name':name,'net':net,'from':source,'to':target,'r20_ohm':r20,'r85_scenario_ohm':r85,
  'track_length_mm':sum(p.get('length_mm',0) for p in path),'via_transitions':sum(p['kind']=='via' for p in path),
  'drop85_scenario_mv_at_0p5a':500*r85,'loss85_scenario_mw_at_0p5a':250*r85,'path':path})
paths=[Path(__file__),pcb,stack_path,ROOT/'scripts/pcb_power_layout.py',ROOT/'scripts/pcb_sd_routes.py']
report={'status':'NATIVE_FORWARD_PATH_DC_ESTIMATES','design_ready':False,
 'resistivity20_ohm_mm_assumed':rho20,'temperature_coefficient_per_c_assumed':alpha,
 'via_plating_mm_assumed':plating,'temperature_scenario_c':[20,85],'paths':outputs,
 'method':'Minimum-resistance single path through actual track endpoints/splits and vias; does not solve current sharing. Pad centers are ideal junctions. Full nominal via barrel assumed for every layer transition.',
 'limits':['Not a certified resistance bound: Cu thickness/etch/temperature/plating assumptions unqualified',
 'No GND plane return, contacts/pads/spreading, IC path, battery/wires/connectors or aging resistance',
 'No self-heating, current capacity, inductance, transient, EMI/RF or coupled thermal model',
 '0.5A is an independent forward-path load scenario, not an allowed pack/USB/player current or simultaneous converter input/output operating point'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(ROOT/'hardware/layout-study/power-trace-dc-estimate.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps([{k:p[k] for k in ['name','track_length_mm','via_transitions','r20_ohm','drop85_scenario_mv_at_0p5a']} for p in outputs],indent=2))
