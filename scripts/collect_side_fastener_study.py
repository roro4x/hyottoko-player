"""Freeze saved side-fastener evidence without declaring design readiness."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/side-fastener-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['side-fastener-check.json','saved-export-check.json','section-render.json']:
 d=json.loads((OUT/name).read_text());assert d['design_ready'] is False
 for rel,h in {**d['source_sha256'],**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
sources=json.loads((OUT/'fastener-source.json').read_text())
for rel,h in sources['snapshot_sha256'].items():assert sha(ROOT/rel)==h,rel
assert not sources['selected_for_final_bom'] and not sources['retail']['order_or_vendor_message_sent']
d=json.loads((OUT/'side-fastener-check.json').read_text())
assert not d['main_pcb_modified'] and not d['print_ready'] and not d['whole_case_retention_complete']
assert len(d['case_checks'])==200 and not d['case_conflicts']
assert len(d['head_size_and_length_endpoint_checks'])==6
assert len(d['discrete_fastener_removal_checks'])==15 and len(d['discrete_lid_lift_checks_after_screw_removal'])==7
saved=json.loads((OUT/'saved-export-check.json').read_text())
assert len(saved['conditional_card_access_checks'])==4
assert all(v['added_volume_mm3']<1e-7 and v['removed_volume_mm3']<1e-7 for v in saved['wide_panel_boolean_comparison'])
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and p.suffix!='.FCBak']
files += [ROOT/'mechanical/build_side_fastener_study.py',ROOT/'mechanical/check_side_fastener_study.py',
          ROOT/'scripts/render_side_fastener_sections.py',Path(__file__)]
for stem in ['build_side_fastener_study','check_side_fastener_study']:
 p=ROOT/'mechanical/reports'/(stem+'.execution.json');e=json.loads(p.read_text())
 assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical'/(stem+'.py'))
 files.append(p)
for rel in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not rel.startswith('http') and rel!='artifact-manifest.json':assert (OUT/rel).exists(),rel
manifest={'status':'SAVED_HORIZONTAL_FASTENER_GEOMETRY_AND_SOURCE_EVIDENCE_PASS',
          'design_ready':False,'print_ready':False,'whole_case_retention_complete':False,'main_pcb_modified':False,
          'scope':'Three candidate screw paths, nominal seating, intact broad panels and saved CAD only; no strength/FDM/whole prototype qualification',
          'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'print_ready':False},indent=2))
