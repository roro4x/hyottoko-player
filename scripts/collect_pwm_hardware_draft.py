"""Freeze the hardware mode change, native checks and updated whole CAD."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];HW=ROOT/'hardware/pwm-draft';MECH=ROOT/'mechanical/pwm-draft'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
prior={}
for rel in ['hardware/integrated-draft/artifact-manifest.json','simulation/power-mode-diagnostic/artifact-manifest.json','mechanical/pcb-spring-retention/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for p in [HW/n for n in ['variant-input.json','native-check.json','via-paste-check.json','simulation-binding.json','preview-check.json']]+[MECH/'assembly-check.json']:
 d=json.loads(p.read_text());assert d['design_ready'] is False
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
r=json.loads((HW/'native-check.json').read_text());assert r['forced_PWM_native_connection'] and r['native_schematic_parity_issues']==0
assert r['complete_nets']==55 and r['tracks_vias']==1209
paste=json.loads((HW/'via-paste-check.json').read_text());assert paste['via_count']==247 and paste['minimum_conservative_gap_mm']>=.1-1e-7
a=json.loads((MECH/'assembly-check.json').read_text());assert a['object_count']==126 and len(a['checks'])==127
assert max(c['intersection_mm3'] for c in a['checks'])<1e-7 and a['case_xyz_mm']==[86.,54.7,4.9]
e=json.loads((ROOT/'mechanical/reports/build_pwm_hardware_assembly.execution.json').read_text())
assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical/build_pwm_hardware_assembly.py')
for out in [HW,MECH]:
 for link in re.findall(r'\]\(([^)]+)\)',(out/'README.md').read_text()):
  if not link.startswith('http'):assert (out/link).exists(),link
 files=[p for p in out.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix not in ['.kicad_prl','.FCStd1']]
 files += [ROOT/p for p in ['scripts/build_pwm_hardware_draft.py','scripts/check_pwm_hardware_draft.py','scripts/render_pwm_hardware_draft.py','scripts/collect_pwm_hardware_draft.py','mechanical/build_pwm_hardware_assembly.py','mechanical/reports/build_pwm_hardware_assembly.execution.json']]
 result={'status':'PWM_HARDWARE_AND_NOMINAL_ASSEMBLY_VERIFIED_FULL_PROTOTYPE_OPEN','design_ready':False,'print_ready':False,
  'battery_selected':False,'full_power_qualified':False,'prior_manifests_unchanged':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
 (out/'artifact-manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(str(out.relative_to(ROOT)),len(result['files']),'files frozen')
