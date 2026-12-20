"""Freeze isolated stress evidence; assert review gates remain open."""
from pathlib import Path
import json,hashlib,gzip,zipfile,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/power-load-step'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['native-input.json','load-step-check.json']:
 d=json.loads((OUT/name).read_text());assert d['design_ready'] is False
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
r=json.loads((OUT/'load-step-check.json').read_text());assert len(r['cases'])==4
for c in r['cases']:
 e=json.loads((OUT/(c['name']+'.execution.json')).read_text())
 assert not e['error_messages'] and not e['controlled_exit_events'] and all(v==0 for v in e['command_status'].values())
 assert c['external_KVL_numerical_convergence_qualified'] is False
 with gzip.open(OUT/(c['name']+'.dat.gz'),'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
 if c['load_has_low_voltage_rolloff']:
  assert abs(c['initial_output_v'])<.001
  assert c['whole_trace_inductor_minmax_a'][0]<-.5
  assert all(w['within_ESP32_3p0_3p6V_band'] for w in c['windows'].values())
 else:assert c['initial_constant_current_sink_has_unphysical_negative_rail']
comparison=json.loads((OUT/'vendor-current/comparison.json').read_text())
archive=OUT/'vendor-current/SLVMBA5-current.zip';assert sha(archive)==comparison['archive_sha256']
assert comparison['byte_identical_to_existing']
with zipfile.ZipFile(archive) as z:assert hashlib.sha256(z.read(comparison['model_member'])).hexdigest()==comparison['existing_member_sha256']
prior={}
for rel in ['simulation/artifact-manifest.json','hardware/alps-rc-study/artifact-manifest.json','mechanical/pcb-spring-retention/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='artifact-manifest.json']
files += [ROOT/'scripts'/s for s in ['build_power_load_step.py','analyze_power_load_step.py','collect_power_load_step.py','run_ngspice_shared.py']]
report={'status':'INTEGRITY_PASS_MODEL_APPLICABILITY_AND_FULL_POWER_OPEN','design_ready':False,'battery_selected':False,
 'prior_manifests_unchanged':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(files)}}
(OUT/'artifact-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(files),'prior_manifests_unchanged':prior},indent=2))
