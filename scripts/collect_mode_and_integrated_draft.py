"""Verify and freeze the paired mode study and consolidated native KiCad project."""
from pathlib import Path
import hashlib,json,gzip,re
ROOT=Path(__file__).resolve().parents[1];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
prior={}
for rel in ['simulation/power-load-step/artifact-manifest.json','hardware/alps-rc-study/artifact-manifest.json','mechanical/pcb-spring-retention/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for folder,reports,scripts in [
 ('simulation/power-mode-diagnostic',['native-input.json','mode-check.json'],['build_power_mode_diagnostic.py','analyze_power_mode_diagnostic.py','run_ngspice_shared.py']),
 ('hardware/integrated-draft',['consolidation-check.json','native-check.json'],['build_integrated_kicad_draft.py','check_integrated_kicad_draft.py'])]:
 out=ROOT/folder
 for filename in reports:
  d=json.loads((out/filename).read_text());assert d['design_ready'] is False
  for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
 if folder.startswith('simulation'):
  r=json.loads((out/'mode-check.json').read_text());assert len(r['cases'])==3
  for c in r['cases']:
   e=json.loads((out/(c['name']+'.execution.json')).read_text());assert not e['error_messages'] and not e['controlled_exit_events']
   assert all(v==0 for v in e['command_status'].values())
   with gzip.open(out/(c['name']+'.dat.gz'),'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
   assert c['all_checked_window_VOUT_within3p0_3p6']
   if c['mode']=='forced_PWM':assert c['whole_IL_minmax_a'][0]>-1e-6
   else:assert c['whole_IL_minmax_a'][0]<-.5
 else:
  r=json.loads((out/'native-check.json').read_text());assert r['linked_instance_paths']==96 and r['native_schematic_parity_issues']==0
  assert r['GUI_update_roundtrip_qualified'] is False
 for link in re.findall(r'\]\(([^)]+)\)',(out/'README.md').read_text()):
  if not link.startswith('http'):assert (out/link).exists(),link
 files=[p for p in out.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix not in ['.kicad_prl']]
 files += [ROOT/'scripts'/s for s in scripts+['collect_mode_and_integrated_draft.py']]
 manifest={'status':'INTEGRITY_AND_SCOPED_CHECKS_PASS_FULL_PROTOTYPE_OPEN','design_ready':False,'print_ready':False,
  'prior_manifests_unchanged':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
 (out/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(folder,len(files),'files; full prototype remains open')
