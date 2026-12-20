"""Freeze right-edge hook geometry evidence; keep readiness explicitly false."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/right-hook-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['right-hook-check.json','saved-export-check.json','preview-render.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in d['source_sha256'].items():assert sha(ROOT/rel)==h,rel
r=json.loads((OUT/'right-hook-check.json').read_text())
v=json.loads((OUT/'saved-export-check.json').read_text())
assert r['status']=='RIGID_HOOK_PATH_SCREEN_PASS' and not r['sampled_assembly_conflicts']
assert len(r['sampled_assembly_path'])==97 and not r['closed_case_conflicts']
assert len(r['closed_case_checks'])==v['case_checks']==200
assert not r['print_ready'] and not r['retention_strength_qualified'] and not r['continuous_path_certified']
assert v['whole_lower_shell_removed_volume_mm3']<1e-7
assert all(max(p['removed_mm3'],p['added_mm3'])<1e-7 for p in v['panel_comparison'])
assert len(v['conditional_card_access_checks'])==4 and all(p['intersection_mm3']<1e-7 for p in v['conditional_card_access_checks'])
assert len(v['continuous_hook_pack_x_separation'])==2
assert all(p['continuous_x_separation_lower_bound_mm']>.14 for p in v['continuous_hook_pack_x_separation'])
counts={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/closed-case-study/artifact-manifest.json',
            'mechanical/mount-site-study/artifact-manifest.json','mechanical/side-fastener-study/artifact-manifest.json']:
 p=ROOT/rel;d=json.loads(p.read_text())
 for name,h in d['files'].items():assert sha(ROOT/name)==h,name
 counts[rel]=len(d['files'])
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and p.suffix!='.FCBak']
files += [ROOT/'mechanical/build_right_hook_study.py',ROOT/'mechanical/check_right_hook_study.py',
          ROOT/'scripts/render_right_hook_study.py',Path(__file__)]
for stem in ['build_right_hook_study','check_right_hook_study']:
 p=ROOT/'mechanical/reports'/(stem+'.execution.json');d=json.loads(p.read_text())
 assert d['success'] and d['returncode']==0 and d['source_sha256']==sha(ROOT/'mechanical'/(stem+'.py'))
 files.append(p)
for rel in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not rel.startswith('http') and rel!='artifact-manifest.json':assert (OUT/rel).exists(),rel
manifest={'status':'RIGHT_HOOK_NOMINAL_GEOMETRY_AND_HOOK_PACK_SEPARATION_EVIDENCE_PASS',
          'design_ready':False,'print_ready':False,'retention_strength_qualified':False,
          'continuous_whole_lid_path_certified':False,'main_pcb_modified':False,
          'scope':'Nominal rigid hooks, sampled whole assembly path, continuous hook/pack X separation and source integrity only',
          'prior_manifests_checked':counts,
          'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'prior_manifests_checked':counts},indent=2))
