"""Check report provenance and preserve the incomplete manufacturing gates."""
import json,hashlib
from pathlib import Path
from collections import Counter
from sexp import loads,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/milling-study'
MECH=ROOT/'mechanical/reports/usb4500-milling'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
geom=read(OUT/'geometry.json');milling=read(MECH/'report.json');parity=read(MECH/'native-parity.json')
for report in [geom,milling,parity]:
 for key in ['source_sha256','outputs_sha256']:
  for path,value in report.get(key,{}).items():assert sha(ROOT/path)==value,path
for case in milling['cases']:assert sha(MECH/(case['case']+'.step'))==case['step_sha256']
for name in ['study_usb4500_milling','check_usb4500_native_step']:
 log=read(ROOT/f'mechanical/reports/{name}.execution.json')
 assert log['success'] and log['returncode']==0
 assert sha(Path(log['source']))==log['source_sha256']
original=ROOT/'hardware/rev-c/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod'
candidate=next((OUT/'libraries/HyottokoUSB.pretty').glob('*.kicad_mod'))
assert children(loads(original.read_text()),'pad')==children(loads(candidate.read_text()),'pad')
drc=read(OUT/'drc.json');types=Counter(a['type'] for a in drc['violations'])
assert types=={'copper_edge_clearance':16}
assert len(drc['unconnected_items'])==6
assert not list(OUT.glob('*.kicad_dru')) and not list(OUT.glob('*.kicad_pro'))
assert geom['design_ready'] is False and milling['design_ready'] is False
assert parity['z_parity_proven'] is False
assert parity['status']=='NOMINAL_XY_SECTION_PARITY_PASS'
assert milling['longitudinal_tolerance_chain']['independent_component_worst_body_to_flat_edge_mm']<0
paths=[p for p in OUT.rglob('*') if p.is_file() and p.suffix!='.kicad_prl' and p.name!='manifest.json']
paths+=list(MECH.glob('*'))
paths += [ROOT/'scripts'/n for n in ['build_usb4500_milling_coupon.py','collect_usb4500_milling_artifacts.py','render_usb4500_milling.py','run_freecad_headless.py']]
paths += [ROOT/'mechanical'/n for n in ['study_usb4500_milling.py','check_usb4500_native_step.py']]
paths += [ROOT/'mechanical/reports'/n for n in ['study_usb4500_milling.execution.json','check_usb4500_native_step.execution.json']]
paths += [original,ROOT/'docs/datasheets/gct-usb4500-drawing.pdf',ROOT/'docs/research/sources/usb4500-manufacturing-2026-10-22.json']
report={'status':'DIAGNOSTIC_ARTIFACTS_VERIFIED_MANUFACTURING_OPEN','design_ready':False,
 'checks':{'unchanged_original_pad_definitions':True,'native_xy_section_parity':True,
 'nominal_collision_free_candidates':sum(c['nominal_intersection_mm3']<1e-8 for c in milling['cases']),
 'drc_violations':dict(types),'unconnected_items':len(drc['unconnected_items']),
 'z_parity_proven':False,'fabricator_qualified':False,'component_tolerance_clearance_qualified':False},
 'files_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
(OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files_sha256']),'checks':report['checks']},indent=2))
