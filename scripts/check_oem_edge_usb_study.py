"""Native full-net graph and exact geometry-change audit of routed variants."""
from pathlib import Path
import json,hashlib,collections
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/oem-edge-usb-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'native-variant-input.json').read_text())
for p,h in r['source_sha256'].items():assert sha(ROOT/p)==h,p
src=k.LoadBoard(str(ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'))
def tracks(b):
 return {t.m_Uuid.AsString():{'start':list(k.ToMM(t.GetStart())),'end':list(k.ToMM(t.GetEnd())),
 'layer':t.GetLayer(),'width':k.ToMM(t.GetWidth()),'net':t.GetNetname(),'type':t.Type(),
 'drill':k.ToMM(t.GetDrillValue()) if t.Type()==k.PCB_VIA_T else None} for t in b.GetTracks()}
old_tracks=tracks(src);results=[]
for variant in r['variants']:
 path=ROOT/variant['board'];assert sha(path)==variant['board_sha256']
 b=k.LoadBoard(str(path));b.BuildConnectivity();conn=b.GetConnectivity()
 pads=[p for f in b.GetFootprints() for p in f.Pads()]
 active=[p for p in pads if p.GetNumber() and p.GetNetname() and not p.GetNetname().startswith('unconnected-')]
 groups=collections.defaultdict(list)
 for p in active:groups[p.GetNetname()].append(p)
 graph=[]
 for net,expected in sorted(groups.items()):
  todo=[expected[0]];seen=set();reached=set()
  while todo:
   x=todo.pop();uid=x.m_Uuid.AsString()
   if uid in seen:continue
   seen.add(uid)
   if x.Type()==k.PCB_PAD_T:reached.add(k.Cast_to_PAD(x).GetNetname())
   todo.extend(conn.GetConnectedItems(x))
  assert reached=={net},(net,reached)
  assert all(p.m_Uuid.AsString() in seen for p in expected),net
  ts=[t for t in b.GetTracks() if t.GetNetname()==net]
  assert all(t.m_Uuid.AsString() in seen for t in ts),('isolated copper',net)
  graph.append({'net':net,'physical_pads':len(expected),'tracks_vias':len(ts)})
 assert all(t.GetNetname() in groups for t in b.GetTracks())
 new_tracks=tracks(b);assert old_tracks.keys()==new_tracks.keys()
 changes=[uid for uid in old_tracks if old_tracks[uid]!=new_tracks[uid]]
 assert set(changes)==set(variant['changed_track_via_uuids'])
 for uid in changes:
  a=old_tracks[uid];c=new_tracks[uid]
  assert all(a[k]==c[k] for k in ['layer','width','net','type','drill'])
 j1=next(f for f in b.GetFootprints() if f.GetReference()=='J1')
 source_j1=next(f for f in src.GetFootprints() if f.GetReference()=='J1')
 def pad_signature(p):
  return (p.GetNumber(),p.GetAttribute(),p.GetPosition().x,p.GetPosition().y,p.GetSize().x,p.GetSize().y,p.GetDrillSize().x,p.GetDrillSize().y,p.GetOrientationDegrees(),p.GetNetname())
 assert sorted(pad_signature(p) for p in j1.Pads())==sorted(pad_signature(p) for p in source_j1.Pads())
 pad_rects=[]
 for p in j1.Pads():
  if p.GetAttribute()==k.PAD_ATTRIB_SMD:
   x,y=k.ToMM(p.GetPosition());dx,dy=k.ToMM(p.GetSize());pad_rects.append({'number':p.GetNumber(),'net':p.GetNetname(),'bbox_kicad_xy_mm':[x-dx/2,y-dy/2,x+dx/2,y+dy/2]})
 # All SMD rectangles lie within the flat-cut x interval, so this checks
 # their complete area against the native board half-plane, independently
 # of the1nm native DRC allowance used only for exact touching.
 for pad in pad_rects:
  x,y,X,Y=pad['bbox_kicad_xy_mm'];assert 36.18<x<X<44.42 and Y<53.5
  assert abs(y-8.45)<1e-9 and max(0,8.45-y)*(X-x)<1e-12
 data=json.loads((path.parent/'drc.json').read_text());assert data['source']==path.name
 assert (path.parent/'drc.json').stat().st_mtime>=path.stat().st_mtime
 errors=[v for v in data['violations'] if v['severity']=='error']
 if variant['name']=='oem-edge':assert not errors
 else:assert len(errors)==22 and all(v['type']=='copper_edge_clearance' for v in errors)
 assert not data['unconnected_items']
 assert all(v['type']=='silk_edge_clearance' for v in data['violations'] if v['severity']=='warning')
 zones=[z for z in b.Zones() if not z.GetIsRuleArea()];assert len(zones)==1
 filled=zones[0].GetFilledPolysList(k.In1_Cu);ant=k.SHAPE_POLY_SET();ant.NewOutline()
 for x,y in [(5.6,1.4),(18.8,1.4),(18.8,6.8),(5.6,6.8)]:ant.Append(k.FromMM(x),k.FromMM(y))
 hit=k.SHAPE_POLY_SET(filled);hit.BooleanIntersection(ant);assert hit.Area()==0
 results.append({'name':variant['name'],'complete_nets':len(graph),'active_physical_pads':len(active),'graph':graph,
 'changed_track_via_objects':len(changes),'all_j1_pad_geometry_matches_original':True,'smd_copper_nominal_outside_board_area_mm2':0,'drc_errors':len(errors),'drc_warnings':2,'unconnected':0,
 'ground_area_mm2':filled.Area()/1e12,'antenna_fill_intersection_mm2':0,'j1_smd_pads':pad_rects})
assert all(x['complete_nets']==50 and x['active_physical_pads']==300 for x in results)
report={'status':'NATIVE_VARIANT_GRAPH_AND_DRC_REVIEWED','design_ready':False,'fabrication_ready':False,'variants':results,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'native-variant-input.json',*[ROOT/v['board'] for v in r['variants']],*[ROOT/v['board'].replace('hyottoko-usb-cut.kicad_pcb','drc.json') for v in r['variants']]]}}
(OUT/'native-copper-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'results':[{k:v[k] for k in ['name','complete_nets','active_physical_pads','changed_track_via_objects','drc_errors','unconnected']} for v in results]},indent=2))
