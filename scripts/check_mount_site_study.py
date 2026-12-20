"""Independent native collision checks and saved source/artifact integrity."""
from pathlib import Path
import hashlib,json
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/mount-site-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
screen=json.loads((OUT/'mount-sites.json').read_text())
study=json.loads((OUT/'bottom-support-check.json').read_text())
for report in [screen,study]:
 for name,h in report['source_sha256'].items():assert sha(ROOT/name)==h,name
 assert not report['design_ready'] and not report['main_pcb_modified']
for name,h in study['artifact_sha256'].items():assert sha(ROOT/name)==h,name
b=k.LoadBoard(str(ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'))
layers=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.B_Cu];shapes=[];bottom=[];owners=[]
for fp in b.GetFootprints():
 for p in fp.Pads():
  owners.append(p)
  for layer in layers:
   if p.IsOnLayer(layer):
    s=p.GetEffectiveShape(layer);shapes.append(s)
    if layer==k.B_Cu:bottom.append(s)
for t in b.GetTracks():
 owners.append(t);s=t.GetEffectiveShape();shapes.append(s)
 if t.IsOnLayer(k.B_Cu):bottom.append(s)
def circle(xy,r):return k.SHAPE_CIRCLE(k.VECTOR2I(k.FromMM(xy[0]),k.FromMM(xy[1])),k.FromMM(r))
def hits(items,c,gap):return sum(s.Collide(c,k.FromMM(gap)) for s in items)
# Use shape-vs-shape collision here, independently of screening Distance().
blocked=[]
for row in screen['body_free_grid_sites']:
 count=hits(shapes,circle(row['xy_mm'],.75),.25)
 assert count>0,row
 blocked.append(count)
assert len(blocked)==screen['body_and_reserve_free_grid_sites']==32
support_rows=[]
for xy in study['support_centers_kicad_xy_mm']:
 count=hits(bottom,circle(xy,1.5),.2)
 assert count==0,(xy,count)
 support_rows.append({'xy_mm':xy,'native_bottom_copper_collisions_at_0p2_gap':count})
assert len(support_rows)==3 and not study['post_conflicts']
execution=ROOT/'mechanical/reports/build_bottom_support_study.execution.json'
e=json.loads(execution.read_text())
assert e['success'] and e['returncode']==0
assert e['source_sha256']==sha(ROOT/'mechanical/build_bottom_support_study.py')
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/closed-case-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for name,h in d['files'].items():assert sha(ROOT/name)==h,name
 prior[rel]=len(d['files'])
result={'status':'INDEPENDENT_NATIVE_COLLISION_CHECK_PASS','design_ready':False,
 'main_pcb_modified':False,'blocked_through_hole_sites':len(blocked),
 'holeless_supports':support_rows,'prior_manifests_checked':prior,
 'limits':'Verifies nominal geometry and source integrity; not retention, PCB deflection, FDM capability, mask datum or fabrication release',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'mount-sites.json',OUT/'bottom-support-check.json',execution]}}
(OUT/'independent-check.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
