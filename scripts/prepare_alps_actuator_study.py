"""Native PCB XY extraction and actual backside copper clearance for eight supports."""
from pathlib import Path
import hashlib,json
import pcbnew as k

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/alps-actuator-study'
PCB=ROOT/'hardware/alps-rc-study/hyottoko-alps-rc.kicad_pcb';b=k.LoadBoard(str(PCB))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
layout={};bottom=[]
for f in b.GetFootprints():
 ref=f.GetReference();bb=f.GetBoundingBox(False,False);x,y=k.ToMM(f.GetPosition())
 layout[ref]={'origin_mm':[x,y],'angle_deg':f.GetOrientationDegrees(),
  'footprint':str(f.GetFPID().GetLibItemName()),'bbox_mm':[k.ToMM(bb.GetX()),k.ToMM(bb.GetY()),k.ToMM(bb.GetRight()),k.ToMM(bb.GetBottom())]}
 for p in f.Pads():
  if p.IsOnLayer(k.B_Cu):bottom.append((p.GetEffectiveShape(k.B_Cu),ref+'/'+p.GetNumber()))
for t in b.GetTracks():
 if t.IsOnLayer(k.B_Cu):bottom.append((t.GetEffectiveShape(),t.GetNetname()))
sites=[(9.5,11.5,1.5),(43,33.5,1.5),(6.5,39.5,1.5)]+[(5.6+8.5*i,49.5,1.25) for i in range(5)]
checks=[]
for x,y,r in sites:
 circle=k.SHAPE_CIRCLE(k.VECTOR2I(k.FromMM(x),k.FromMM(y)),k.FromMM(r))
 hits=[owner for s,owner in bottom if s.Collide(circle,k.FromMM(.2))]
 assert not hits,(x,y,hits)
 checks.append({'xy_mm':[x,y],'radius_mm':r,'backside_copper_clearance_at_least_mm':.2})
report={'design_ready':False,'layout':layout,'bottom_supports':checks,
 'nominal_FCu_z_mm':1.49468,'nominal_bare_mask_bottom_z_mm':.7,
 'scope':'Native XY and B.Cu physical copper clearance; support load/material, soldermask thickness and FDM errors not qualified',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),PCB,ROOT/'hardware/stackup-study/stackup.json']}}
(OUT/'native-input.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'supports':len(checks),'native_components':len(layout)},indent=2))
