"""Verify saved whole-case evidence and unchanged authoritative main design."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/closed-case-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for rel in ['assembly-check.json','saved-export-check.json','preview-render.json']:
 d=json.loads((OUT/rel).read_text());assert d['design_ready'] is False
 for name,h in d['source_sha256'].items():assert sha(ROOT/name)==h,name
assembly=json.loads((OUT/'assembly-check.json').read_text())
assert not assembly['main_pcb_modified'] and not assembly['print_ready']
assert assembly['case_intersection_conflicts']==[] and len(assembly['case_intersection_checks'])==188
assert len(assembly['conditional_card_access_checks'])==4 and all(c['intersection_mm3']<1e-7 for c in assembly['conditional_card_access_checks'])
assert assembly['usb_intersection_native_as_is_mm3']>18 and assembly['usb_intersection_diagnostic_notch_mm3']<1e-7
assert sha(OUT/'whole-card-case-study.step')==assembly['step_sha256']
for name,script in [('build_closed_case_study.execution.json','build_closed_case_study.py'),
                    ('check_closed_case_exports.execution.json','check_closed_case_exports.py')]:
 d=json.loads((ROOT/'mechanical/reports'/name).read_text())
 assert d['success'] and d['returncode']==0 and d['source_sha256']==sha(ROOT/'mechanical'/script)
sources=ROOT/'docs/research/sources/usb-candidate-screen-2026-10-22'
screen=json.loads((sources/'screen.json').read_text());assert screen['selected_replacement_mpn'] is None
for name,h in screen['document_sha256'].items():assert sha(ROOT/name)==h,name
for row in screen['retail_checks']:assert sha(ROOT/row['snapshot'])==row['sha256'],row['mpn']
counts={}
for rel in ['hardware/layout-study/artifact-manifest.json','hardware/blocks/usb/hirose-study/artifact-manifest.json',
            'mechanical/reports/cx90m-reference/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for name,h in d['files'].items():assert sha(ROOT/name)==h,name
 counts[rel]=len(d['files'])
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and not p.name.endswith(('.FCBak','.kicad_prl'))]
files+=list(sources.iterdir())
files+=[ROOT/p for p in screen['document_sha256']]
files+=[ROOT/'mechanical/build_closed_case_study.py',ROOT/'mechanical/check_closed_case_exports.py',
        ROOT/'scripts/render_closed_case_study.py',Path(__file__),
        ROOT/'mechanical/reports/build_closed_case_study.execution.json',ROOT/'mechanical/reports/check_closed_case_exports.execution.json']
files += [ROOT/p for p in assembly['source_sha256']]
manifest={'status':'WHOLE_CARD_GEOMETRY_AND_SOURCE_EVIDENCE_PASS','design_ready':False,'print_ready':False,'main_pcb_modified':False,
          'scope':'Saved shell, diagnostic PCB geometry, stated component envelopes and source provenance only; full prototype requirements remain open',
          'unchanged_prior_artifacts_checked':counts,
          'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'unchanged_prior_artifacts_checked':counts},indent=2))
