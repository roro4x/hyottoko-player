"""Freeze the nominal CAD candidate, numerical evidence and explicit open gates."""
from pathlib import Path
import hashlib,json,re

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/pcb-spring-retention'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['native-input.json','assembly-check.json','saved-export-check.json','contact-fem-report.json','rigid-capture-check.json','preview-render.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
for stem in ['build_pcb_spring_retention','check_pcb_spring_retention']:
 e=json.loads((ROOT/'mechanical/reports'/(stem+'.execution.json')).read_text())
 assert e['success'] and e['returncode']==0
 assert e['source_sha256']==sha(ROOT/'mechanical'/(stem+'.py'))
a=json.loads((OUT/'assembly-check.json').read_text())
assert a['object_count']==126 and a['upper_spring_count']==5
for key,count in [('new_body_checks',875),('shifted_PCB_case_checks',212),('continuous_updated_actuation_checks',620),('sampled_removal_checks',5750),('continuous_spring_removal_checks',575)]:
 assert len(a[key])==count and max(r['intersection_mm3'] for r in a[key])<1e-7,key
r=json.loads((OUT/'contact-fem-report.json').read_text());assert len(r['rows'])==24
assert max(x['last_force_relative_change'] for x in r['convergence'])<.007
assert any(x['last_peak_stress_relative_change']>.17 for x in r['convergence'])
lp=json.loads((OUT/'rigid-capture-check.json').read_text());assert lp['rear_only_unbounded']
cases=lp['rear_plus_front_cases'];assert cases[2]['module_roof_residual_gap_mm']>0 and cases[3]['roof_contact_risk']
prior={}
for rel in ['mechanical/alps-actuator-study/artifact-manifest.json','hardware/alps-rc-study/artifact-manifest.json','mechanical/retention-analysis/artifact-manifest.json','mechanical/five-screw-case-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json'
       and p.suffix in ['.FCStd','.step','.stl','.json','.md','.png','.svg','.npz']]
files += [ROOT/p for p in ['scripts/prepare_pcb_spring_retention.py','mechanical/build_pcb_spring_retention.py',
 'mechanical/check_pcb_spring_retention.py','scripts/linear_elasticity_2d.py','scripts/analyze_pcb_spring_contact.py',
 'scripts/check_rigid_pcb_capture.py','scripts/render_pcb_spring_retention.py','scripts/collect_pcb_spring_retention.py',
 'mechanical/reports/build_pcb_spring_retention.execution.json','mechanical/reports/check_pcb_spring_retention.execution.json']]
report={'status':'NOMINAL_CAPTURE_AND_LOCAL_CONTACT_SOLVED_LOAD_AND_TOLERANCE_OPEN','design_ready':False,'print_ready':False,
 'upper_PCB_retention_nominal_geometry':True,'full_tolerance_qualified':False,'printed_strength_qualified':False,
 'battery_selected':False,'prior_manifests_unchanged':prior,
 'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files']),'prior_manifests_unchanged':prior},indent=2))
