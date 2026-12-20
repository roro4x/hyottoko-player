"""Integrity snapshot of USB alternatives, without accepting the main design."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/hirose-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
comparison=json.loads((OUT/'comparison.json').read_text());assert comparison['design_ready'] is False and comparison['main_pcb_modified'] is False
for name,h in comparison['source_sha256'].items():assert sha(ROOT/name)==h,name
main=json.loads((ROOT/'hardware/layout-study/artifact-manifest.json').read_text())
assert all(sha(ROOT/name)==h for name,h in main['files'].items())
step=json.loads((OUT/'native-step-check.json').read_text());assert step['status']=='NATIVE_COUPON_BOARD_STEP_PASS' and step['connector_model_included'] is False
for name,h in step['source_sha256'].items():assert sha(ROOT/name)==h,name
assert sha(OUT/'native-custom-board.FCStd')==step['fcstd_sha256']
selection=ROOT/'docs/research/sources/cx90m-usb/selection.json';data=json.loads(selection.read_text());assert not data['selected_for_main_bom'] and not data['orders_placed']
for src in data['sources']:
 if src.get('local'):assert sha(ROOT/src['local'])==src['sha256']
files=[p for p in OUT.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and not p.name.endswith(('.FCBak','.kicad_prl'))]
files+=list((ROOT/'docs/research/sources/cx90m-usb').iterdir())
files += [ROOT/'docs/datasheets/hirose-cx-catalog-chipdip.pdf',ROOT/'docs/research/usb-midmount-candidates-2026-10-22.md',
 ROOT/'scripts/build_cx90m_candidate.py',ROOT/'scripts/check_cx90m_candidate.py',ROOT/'scripts/render_cx90m_candidate.py',Path(__file__),
 ROOT/'mechanical/check_cx90m_coupon.py',ROOT/'mechanical/reports/check_cx90m_coupon.execution.json']
files += [ROOT/p for p in comparison['source_sha256']]
manifest={'status':'SOURCE_AND_NATIVE_COUPON_EVIDENCE_PASS','design_ready':False,'main_pcb_modified':False,
 'scope':'Integrity of four candidate coupons, public-source snapshots and board-only STEP probes. Not connector-fit or fabrication acceptance.',
 'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),'main_pcb_modified':False},indent=2))
