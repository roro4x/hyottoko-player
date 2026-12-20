"""Validate local mechanics evidence without converting it into approval."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/retention-analysis'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['model-input.json','fem-report.json','preview-render.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in d['source_sha256'].items():assert sha(ROOT/rel)==h,rel
r=json.loads((OUT/'fem-report.json').read_text());inp=json.loads((OUT/'model-input.json').read_text())
assert len(r['results'])==24 and len(r['mesh_refinement'])==6
assert len(inp['subset_checks'])==6 and all(x['volume_outside_actual_parent_mm3']<1e-7 for x in inp['subset_checks'])
assert not r['strength_qualified']
assert r['patch_test']['affine_displacement_max_error_mm']<1e-12
assert r['patch_test']['uniform_stress_max_error_MPa']<1e-8
assert r['slender_beam_benchmark']['finest_relative_error']<.03
assert all(x['force_balance_N']<1e-7 and x['moment_balance_Nmm']<1e-7 for x in r['results'])
assert all(x['last_compliance_relative_change']<.02 for x in r['mesh_refinement'])
# A converged displacement must not silently become a converged peak stress.
assert all(x['last_peak_stress_relative_change']>.1 for x in r['mesh_refinement'])
e05=next(x for x in r['boundary_error_scenarios'] if x['independent_boundary_position_scenario_mm']==.05)
assert abs(e05['root_keeper_min_gap_mm'])<1e-9 and not e05['strict_positive_fit_and_capture']
execution=ROOT/'mechanical/reports/export_retention_fem_geometry.execution.json'
e=json.loads(execution.read_text());assert e['success'] and e['returncode']==0
assert e['source_sha256']==sha(ROOT/'mechanical/export_retention_fem_geometry.py')
counts={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/side-fastener-study/artifact-manifest.json','mechanical/right-hook-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for name,h in d['files'].items():assert sha(ROOT/name)==h,name
 counts[rel]=len(d['files'])
candidate=ROOT/'docs/research/sources/aky0300-screen-2026-10-22/screen.json'
c=json.loads(candidate.read_text());assert not c['rf_retail_purchase_qualified']
for name,h in c['source_sha256'].items():assert sha(ROOT/name)==h,name
for rel in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not rel.startswith('http') and rel!='artifact-manifest.json':assert (OUT/rel).exists(),rel
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json']
files += [ROOT/'mechanical/export_retention_fem_geometry.py',ROOT/'scripts/analyze_retention_fem.py',
          ROOT/'scripts/render_retention_analysis.py',Path(__file__),execution,
          ROOT/'simulation/requirements-mechanics.txt',ROOT/'docs/datasheets/prusament-petg-v1p1.pdf',
          ROOT/'docs/research/narrow-battery-next-2026-10-22.md',candidate,*[ROOT/name for name in c['source_sha256']]]
manifest={'status':'LOCAL_NUMERICAL_AND_TOLERANCE_EVIDENCE_PASS_NOT_STRENGTH_APPROVAL',
          'design_ready':False,'strength_qualified':False,'print_ready':False,'main_pcb_modified':False,
          'cad_modified':False,'peak_stress_converged':False,'current_fit_has_positive_margin_at_0p05_boundary_error':False,
          'scope':'Validated local isotropic models and explicit fit scenarios; full mechanics and printed strength remain unqualified',
          'prior_manifests_checked':counts,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'prior_manifests_checked':counts},indent=2))
