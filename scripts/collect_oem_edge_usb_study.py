"""Freeze OEM-land/edge-process candidate; preserve unapproved factory status."""
from pathlib import Path
import json,hashlib,re
from sexp import loads,children,child
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/oem-edge-usb-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['native-variant-input.json','native-copper-check.json','native-assembly-check.json','preview-render.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
n=json.loads((OUT/'native-copper-check.json').read_text());v=n['variants'][0]
assert (v['drc_errors'],v['unconnected'],v['complete_nets'],v['active_physical_pads'])==(0,0,50,300)
assert v['all_j1_pad_geometry_matches_original'] and v['smd_copper_nominal_outside_board_area_mm2']==0
assert v['changed_track_via_objects']==9
rule_path=OUT/'oem-edge/hyottoko-usb-cut.kicad_dru'
rule=children(loads('('+rule_path.read_text()+')'),'rule');assert len(rule)==1
assert child(rule[0],'constraint')[1]=='edge_clearance'
assert child(child(rule[0],'constraint'),'min')[1]=='-0.000001mm'
assert child(rule[0],'severity') is None
assert (OUT/'oem-edge/drc.json').stat().st_mtime>=rule_path.stat().st_mtime
assert json.loads((OUT/'oem-edge/hyottoko-usb-cut.kicad_pro').read_text())['board']['design_settings']['rules']['min_copper_edge_clearance']==.5
mfg=json.loads((OUT/'manufacturing-source-review.json').read_text());assert not mfg['factory_exception_approved'] and mfg['selected_fabricator'] is None
assert not mfg['aisler_current_rules']['full_current_board_meets_these_rules']
a=json.loads((OUT/'native-assembly-check.json').read_text())['variants'][0]
assert a['nominal_usb_intersection_mm3']<1e-7 and abs(a['min_tail_overlap_area_fraction']-.714476922007)<1e-10
exec_path=ROOT/'mechanical/reports/check_oem_edge_usb_assembly.execution.json';e=json.loads(exec_path.read_text())
assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical/check_oem_edge_usb_assembly.py')
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','hardware/native-usb-cut-study/artifact-manifest.json','mechanical/five-screw-case-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix not in ['.FCBak','.kicad_prl','.bak']]
files += [ROOT/p for p in ['scripts/build_oem_edge_usb_study.py','scripts/check_oem_edge_usb_study.py','scripts/render_oem_edge_usb_study.py',
 'scripts/collect_oem_edge_usb_study.py','mechanical/check_oem_edge_usb_assembly.py']];files.append(exec_path)
manifest={'status':'OEM_LAND_NATIVE_GEOMETRY_PASS_FACTORY_PROCESS_UNAPPROVED','design_ready':False,'fabrication_ready':False,
 'main_source_pcb_modified':False,'factory_exception_approved':False,'solder_joint_qualified':False,
 'scope':'OEM SMD geometry retained, exact boundary contact audited,50nets connected, nominal STEP fit; no factory/process or tolerance qualification',
 'prior_manifests_checked':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'prior_manifests_checked':prior},indent=2))
