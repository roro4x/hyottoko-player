"""Freeze conditional geometry evidence; readiness remains false."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/five-screw-case-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['battery-candidate.json','five-screw-check.json','saved-export-check.json','preview-render.json','section-render.json']:
 d=json.loads((OUT/name).read_text())
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
r=json.loads((OUT/'five-screw-check.json').read_text())
assert not any(r[k] for k in ['print_ready','design_ready','battery_bom_selected','strength_qualified','main_pcb_modified'])
assert len(r['case_and_new_body_checks'])==1005 and not r['case_conflicts']
assert len(r['head_length_endpoint_checks'])==10
assert all(c['uncovered_mm3']<1e-7 for c in r['opening_coverage_checks'])
assert all(c['intersection_mm3']<1e-7 for c in r['opening_swept_cover_checks'])
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/side-fastener-study/artifact-manifest.json','mechanical/right-hook-study/artifact-manifest.json','mechanical/retention-analysis/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix!='.FCBak']
for p in ['mechanical/build_five_screw_study.py','mechanical/check_five_screw_study.py','scripts/render_five_screw_study.py','scripts/render_five_screw_sections.py','scripts/collect_five_screw_study.py']:
 files.append(ROOT/p)
for stem in ['build_five_screw_study','check_five_screw_study']:
 p=ROOT/'mechanical/reports'/(stem+'.execution.json');e=json.loads(p.read_text())
 assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical'/(stem+'.py'))
 files.append(p)
for rel in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not rel.startswith('http'):assert (OUT/rel).exists(),rel
manifest={'status':'FIVE_SCREW_CONDITIONAL_GEOMETRY_EVIDENCE_PASS','design_ready':False,'print_ready':False,
 'battery_bom_selected':False,'strength_qualified':False,'main_pcb_modified':False,
 'scope':'Nominal assembly, conservative continuous +Z opening proof, unchanged broad panels and candidate retail evidence; no actual battery/cable/thread/FDM qualification',
 'prior_manifests_checked':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'case_checks':len(r['case_and_new_body_checks']),
 'opening_coverage_checks':len(r['opening_coverage_checks']),'opening_sweep_checks':len(r['opening_swept_cover_checks'])},indent=2))
