"""Test documented and retail-conflicting envelopes; never qualify unknown leads/PCM."""
from pathlib import Path
import json,hashlib
import FreeCAD as App
import Part
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/robiton-fit-study';OUT.mkdir(exist_ok=True)
SRC=ROOT/'mechanical/pwm-draft';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for rel,h in json.loads((SRC/'artifact-manifest.json').read_text())['files'].items():assert sha(ROOT/rel)==h,rel
doc=App.openDocument(str(SRC/'pwm-draft.FCStd'));V=App.Vector
excluded={'UnselectedBatteryVolume','LeadRoutingReserve1','LeadRoutingReserve2'}
objects=[o for o in doc.Objects if hasattr(o,'Shape') and not o.Shape.isNull() and o.Name not in excluded]
rows=[]
for length in [50.,51.]:
    y=(54.7-length)/2
    body=Part.makeBox(34.5,length,3.8,V(50.1,-y-length,.55))
    assert body.isValid()
    checks=[]
    for o in objects:
        checks.append({'fixed':o.Name,'intersection_mm3':body.common(o.Shape).Volume,'distance_mm':body.distToShape(o.Shape)[0]})
    b=body.BoundBox
    rows.append({'length_scenario_mm':length,'body_bbox_xyz_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],
        'checks':checks,'conflicts':[c for c in checks if c['intersection_mm3']>1e-7]})
    if length==51:
        o=doc.getObject('UnselectedBatteryVolume');o.Shape=body
        o.Label='UNSELECTED ROBITON LP383450 conservative 51mm body scenario: conflicts present'
for name in ['LeadRoutingReserve1','LeadRoutingReserve2']:
    doc.removeObject(name)
doc.recompute();target=OUT/'robiton-body-conflict-study.FCStd';doc.saveAs(str(target))
App.closeDocument(doc.Name);doc=App.openDocument(str(target))
assert doc.getObject('UnselectedBatteryVolume').Shape.isValid()
r={'design_ready':False,'battery_selected':False,'case_xyz_mm':[86,54.7,4.9],
    'cases':rows,'nominal_broad_panel_gap_each_mm':.15,
    'limits':['Envelopes only: no manufacturer lead geometry, expansion or PCM thresholds supplied',
        'Old hypothetical wire reserves removed from study copy; replacement wiring remains absent',
        '51mm length is a conservative retail discrepancy scenario, not a validated manufacturer maximum',
        'No case edit, PCB edit, structural, tolerance, battery or full-power qualification'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),SRC/'artifact-manifest.json',SRC/'pwm-draft.FCStd']},
    'artifact_sha256':{str(target.relative_to(ROOT)):sha(target)}}
(OUT/'body-fit-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'cases':[{'length':c['length_scenario_mm'],'conflicts':c['conflicts']} for c in rows]},indent=2))
