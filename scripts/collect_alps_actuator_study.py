"""Freeze nominal actuation study with explicit tolerance failure scenarios and prior integrity."""
from pathlib import Path
import hashlib,json,re
from sexp import loads,children,child

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/alps-actuator-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['native-input.json','assembly-check.json','saved-export-check.json','tolerance-sensitivity.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
for stem in ['build_alps_actuator_study','check_alps_actuator_study']:
 e=json.loads((ROOT/'mechanical/reports'/(stem+'.execution.json')).read_text())
 assert e['success'] and e['returncode']==0
 assert e['source_sha256']==sha(ROOT/'mechanical'/(stem+'.py'))
r=json.loads((OUT/'assembly-check.json').read_text());t=json.loads((OUT/'tolerance-sensitivity.json').read_text())
assert len(r['support_witnesses'])==8 and r['head_to_hole_radial_gap_mm']==.3 and r['skirt_to_sleeve_radial_gap_mm']==.3
assert len(r['continuous_press_plus_lateral_disk_checks'])==595
assert len(r['continuous_new_guide_removal_checks'])==550
assert any(c['preload_risk'] for c in t['Z_scenarios']) # Do not silently pass the unresolved full tolerance chain.
# Current support screen intentionally uses pad/track/via copper: establish no omitted B.Cu fill.
tree=loads((ROOT/'hardware/alps-rc-study/hyottoko-alps-rc.kicad_pcb').read_text())
for z in children(tree,'zone'):
 if child(z,'keepout') is not None:continue
 layer=child(z,'layer');layers=child(z,'layers')
 assert (layer is None or layer[1]!='B.Cu') and (layers is None or 'B.Cu' not in layers[1:])
prior={}
for rel in ['hardware/alps-rc-study/artifact-manifest.json','hardware/oem-edge-usb-study/artifact-manifest.json',
            'mechanical/five-screw-case-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json'
       and p.suffix in ['.FCStd','.step','.stl','.json','.md','.png','.svg']]
files += [ROOT/p for p in ['scripts/prepare_alps_actuator_study.py','mechanical/build_alps_actuator_study.py',
           'mechanical/check_alps_actuator_study.py','scripts/render_alps_actuator_study.py',
           'scripts/collect_alps_actuator_study.py','mechanical/reports/build_alps_actuator_study.execution.json',
           'mechanical/reports/check_alps_actuator_study.execution.json']]
report={'status':'NOMINAL_DIRECT_ACTUATION_PASS_FULL_TOLERANCE_AND_LOADS_OPEN','design_ready':False,'print_ready':False,
 'full_Z_tolerance_qualified':False,'PCB_upper_retention_designed':False,'prior_manifests_unchanged':prior,
 'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files']),'prior_manifests_unchanged':prior},indent=2))
