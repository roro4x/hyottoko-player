"""Freeze native U-cut revision evidence without promoting fabrication readiness."""
from pathlib import Path
import json,hashlib,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/native-usb-cut-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['native-variant-input.json','native-copper-check.json','native-assembly-check.json','preview-render.json']:
 d=json.loads((OUT/name).read_text());assert not d['design_ready']
 for rel,h in {**d.get('source_sha256',{}),**d.get('artifact_sha256',{})}.items():assert sha(ROOT/rel)==h,rel
n=json.loads((OUT/'native-copper-check.json').read_text());a=json.loads((OUT/'native-assembly-check.json').read_text())
assert [(v['drc_errors'],v['unconnected'],v['complete_nets'],v['active_physical_pads']) for v in n['variants']]==[(22,0,50,300),(0,0,50,300)]
assert n['variants'][1]['changed_track_via_objects']==9
assert all(v['nominal_usb_intersection_mm3']<1e-7 for v in a['variants'])
assert all(max(v['board_diff_from_previous_diagnostic_added_removed_mm3'])<1e-7 for v in a['variants'])
epath=ROOT/'mechanical/reports/check_native_usb_cut_assembly.execution.json';e=json.loads(epath.read_text())
assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/'mechanical/check_native_usb_cut_assembly.py')
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/five-screw-case-study/artifact-manifest.json','docs/research/sources/battery-current-screen-2026-10-22/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix not in ['.FCBak','.kicad_prl','.bak']]
files += [ROOT/p for p in ['scripts/build_native_usb_cut_study.py','scripts/check_native_usb_cut_study.py','scripts/render_native_usb_cut_study.py',
 'scripts/collect_native_usb_cut_study.py','mechanical/check_native_usb_cut_assembly.py',
 'docs/datasheets/gct-usb4500-drawing.pdf','hardware/rev-c/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod']]
files.append(epath)
m={'status':'NATIVE_CUT_VARIANTS_AND_NOMINAL_ASSEMBLY_EVIDENCE_SAVED','design_ready':False,'fabrication_ready':False,
 'main_source_pcb_modified':False,'shifted_lands_manufacturer_qualified':False,'solder_joint_qualified':False,
 'scope':'Real native routed PCB variants, full50net graph, nominal case/USB fit and actual tail-area overlap; tolerance/assembly process open',
 'prior_manifests_checked':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({'status':m['status'],'files':len(m['files']),'prior_manifests_checked':prior},indent=2))
