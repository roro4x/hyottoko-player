"""Verify current stackup evidence without promoting manufacturing readiness."""
from pathlib import Path
import json,hashlib
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stackup-study'
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
profile=read(OUT/'stackup.json');check=read(OUT/'native-datum-check.json')
coupon=read(OUT/'coupon-provenance.json');budget=read(ROOT/'hardware/reports/bluetooth-mechanical-budget.json')
packing=read(ROOT/'hardware/layout-study/packing-report.json')
for report in [check,coupon,budget]:
 for name,digest in report['source_sha256'].items():assert sha(ROOT/name)==digest,name
assert sha(ROOT/profile['source_snapshot'])==profile['source_snapshot_sha256']
assert sha(OUT/'stackup-coupon.kicad_pcb')==coupon['board_sha256']
assert sha(OUT/'connector-layered-assembly.step')==check['assembly_step_sha256']
log=read(ROOT/'mechanical/reports/check_explicit_stackup.execution.json')
assert log['success'] and sha(Path(log['source']))==log['source_sha256']
for pcb in [OUT/'stackup-coupon.kicad_pcb',ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb']:
 f=loads(pcb.read_text());stack=child(child(f,'setup'),'stackup')
 actual={l[1]:float(child(l,'thickness')[1]) for l in children(stack,'layer')}
 assert actual=={l['name']:l['thickness_mm'] for l in profile['layers']}
 assert abs(float(child(child(f,'general'),'thickness')[1])-profile['cad_stack_sum_mm'])<1e-8
assert packing['board_sha256']==sha(ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb')
assert packing['stackup_profile']==profile['source_profile'] and packing['stackup_qualified'] is False
assert check['declared_mask_parity_proven'] is False
assert check['connector_core_intersection_mm3']<1e-7
assert abs(check['top_copper_z_native_mm']-.7642)<1e-8
power=read(ROOT/'hardware/layout-study/power-copper-check.json')
for path,value in power['source_sha256'].items():assert sha(ROOT/path)==value,path
assert power['drc_errors']==0 and power['remaining_unconnected_items']==218
paths=[p for p in OUT.iterdir() if p.is_file() and p.suffix!='.kicad_prl' and p.name!='manifest.json']
paths += [ROOT/'scripts'/n for n in ['pcb_stackup.py','build_stackup_coupon.py','bluetooth_mechanical_budget.py','render_stackup_study.py','collect_stackup_artifacts.py']]
paths += [ROOT/'mechanical/check_explicit_stackup.py',ROOT/'mechanical/reports/check_explicit_stackup.execution.json',ROOT/profile['source_snapshot'],ROOT/'hardware/reports/bluetooth-mechanical-budget.json',ROOT/'hardware/layout-study/artifact-manifest.json']
report={'status':'EXPLICIT_NOMINAL_STACKUP_EVIDENCE_VERIFIED','design_ready':False,
 'fabrication_stackup_qualified':False,'closed_enclosure_qualified':False,
 'nominal_copper_datum_verified':True,'mask_export_parity':False,
 'source_profile':profile['source_profile'],'files_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
(OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files_sha256']),'design_ready':False},indent=2))
