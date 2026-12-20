"""Screen the user-provided retailer upper envelope against the conditional hook case."""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/robiton-tolerance-rejection';OUT.mkdir(exist_ok=True)
SRC=ROOT/'mechanical/robiton-hook-candidate';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for rel,h in json.loads((SRC/'artifact-manifest.json').read_text())['files'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(SRC/'robiton-hook-candidate.FCStd'));V=App.Vector
# Centre thickness about Z2.45. 35x51x4.3 is a conservative retailer envelope, not a reconciled OEM spec.
body=Part.makeBox(35.,51.,4.3,V(50.1,-52.85,.3));doc.getObject('UnselectedBatteryVolume').Shape=body
doc.getObject('UnselectedBatteryVolume').Label='REJECTED LP383450 retailer max scenario35x51x4.3; source conflict unresolved'
hits=[]
for o in doc.Objects:
    if not hasattr(o,'Shape') or o.Shape.isNull() or o.Name=='UnselectedBatteryVolume':continue
    hit=body.common(o.Shape).Volume
    if hit>1e-7:hits.append({'object':o.Name,'intersection_mm3':hit})
assert {'LowerShell','UpperShell'}.issubset({h['object'] for h in hits})
doc.recompute();target=OUT/'rejected-lp383450-envelope.FCStd';doc.saveAs(str(target))
r={'battery_selected':False,'design_ready':False,'status':'REJECTED_RETAIL_UPPER_ENVELOPE_FOR_CURRENT_4P9MM_CASE',
    'battery_xyz_mm_scenario':[35,51,4.3],'case_height_mm':4.9,'printed_panel_each_mm_nominal':.4,
    'available_internal_height_mm_nominal':4.1,'minimum_outer_height_without_any_gap_mm':5.1,
    'minimum_outer_height_with0p15mm_each_gap_mm':5.4,'conflicts':hits,
    'limits':['Retailer upper envelope is not reconciled with OEM3.8mm max claim; no contact with manufacturer authorized',
        'No claim all LP383450 units are4.3mm; worst-case fit cannot be accepted from the3.8mm-only candidate',
        'Wires, PCM, isolation and expansion may require more room; no physical assembly proposed'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC/'artifact-manifest.json',SRC/'robiton-hook-candidate.FCStd']},
    'artifact_sha256':{str(target.relative_to(ROOT)):sha(target)}}
(OUT/'rejection-check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'status':r['status'],'conflicts':hits},indent=2))
