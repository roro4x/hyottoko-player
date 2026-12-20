"""Conservative via-circle versus native pad-paste bounding boxes.
Not a stencil/assembly process acceptance; no exclusion for same-net copper.
"""
from pathlib import Path
import json,hashlib,math
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1]
pcb=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb';board=k.LoadBoard(str(pcb))
def mm(v):return k.ToMM(v)
apertures=[]
for fp in board.GetFootprints():
 for pad in fp.Pads():
  for layer in [k.F_Paste,k.B_Paste]:
   if not pad.IsOnLayer(layer):continue
   b=pad.GetBoundingBox();margin=pad.GetSolderPasteMargin(layer)
   # Resolve inherited pad/footprint/board margins. Ignore shrink and use
   # the largest positive axis margin in both global axes conservatively.
   expansion=max(0,mm(margin.x),mm(margin.y))
   apertures.append({'ref':fp.GetReference(),'pin':pad.GetNumber(),'paste_layer':board.GetLayerName(layer),
    'positive_margin_expansion_mm':expansion,
    'bbox_mm':[mm(b.GetLeft())-expansion,mm(b.GetTop())-expansion,mm(b.GetRight())+expansion,mm(b.GetBottom())+expansion]})
checks=[];violations=[]
for via in [v for v in board.GetTracks() if v.Type()==k.PCB_VIA_T]:
 x=mm(via.GetPosition().x);y=mm(via.GetPosition().y);radius=max(mm(via.GetWidth(k.F_Cu)),mm(via.GetWidth(k.B_Cu)))/2
 candidates=[]
 for a in apertures:
  bx,by,bX,bY=a['bbox_mm'];nearest=(max(bx,min(x,bX)),max(by,min(y,bY)))
  candidates.append((math.dist((x,y),nearest)-radius,a))
 gap,aperture=min(candidates,key=lambda t:t[0])
 if gap<.1-1e-7:violations.append((x,y,gap,aperture))
 checks.append({'via_xy_mm':[x,y],'via_net':via.GetNetname(),'via_diameter_mm':radius*2,
  'minimum_conservative_gap_mm':gap,'nearest_paste':aperture})
assert not violations,('Vias lack 0.1mm engineering reserve to paste bounds',violations)
report={'status':'VIA_CIRCLES_OUTSIDE_NATIVE_PAD_PASTE_BOUNDS','design_ready':False,
 'engineering_nominal_gap_target_mm':.1,'target_is_manufacturer_requirement':False,'via_count':len(checks),'native_pad_paste_apertures':len(apertures),
 'minimum_conservative_gap_mm':min(v['minimum_conservative_gap_mm'] for v in checks),
 'checks':sorted(checks,key=lambda v:v['minimum_conservative_gap_mm']),
 'method':'Full via copper circle versus axis-aligned native pad bounding boxes on paste layers; same-net pairs included. Resolved positive paste margins expand bounds isotropically; shrink ignored. Conservative for roundrect/chamfer shapes.',
 'limits':['Declared pad apertures only; no Gerber/stencil process or paste-volume qualification',
 'No drill registration, etch, paste expansion, mask-web or solder-wicking allowance guarantee',
 'Positive nominal gap does not approve untented/filled/tented via manufacturing process'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),pcb]}}
(ROOT/'hardware/layout-study/via-paste-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','via_count','native_pad_paste_apertures','minimum_conservative_gap_mm','design_ready']},indent=2))
