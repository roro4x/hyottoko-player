"""Freeze analytical candidate assessment and verify earlier design snapshots."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/battery-aky0300'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'power-check.json').read_text())
for p,h in r['source_sha256'].items():assert sha(ROOT/p)==h,p
assert not any(r[k] for k in ['design_ready','battery_selected','pcb_modified','switching_simulation','actual_bt_consumption_bound_known'])
assert len(r['scenario_rows'])==336
assert r['ideal_min_battery_current_for_500ma_at4p2v_a']>r['battery_cell_discharge_limit_a']
assert r['current_charger']['within_cell_max_in_factor_scenario']
assert not r['current_charger']['charge_current_alone_requires_replacement']
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/five-screw-case-study/artifact-manifest.json','mechanical/retention-analysis/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for rel in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not rel.startswith('http'):assert (OUT/rel).exists(),rel
index={'retrieved_date':'2026-10-22','pdf':'docs/datasheets/bq25185.pdf',
 'url':'https://www.ti.com/lit/ds/symlink/bq25185.pdf','revision':'SLUSF65B August2026',
 'visually_reviewed_pages':[7,16],'selected':False,'order_or_vendor_message_sent':False,
 'source_sha256':{'docs/datasheets/bq25185.pdf':sha(ROOT/'docs/datasheets/bq25185.pdf')}}
(OUT/'bq25185-source.json').write_text(json.dumps(index,indent=2)+'\n')
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json']
files += [Path(__file__),ROOT/'scripts/analyze_aky0300_power.py',ROOT/'docs/datasheets/bq25185.pdf']
m={'status':'ANALYTICAL_POWER_LIMIT_EVIDENCE_PASS_NOT_DEVICE_QUALIFICATION','design_ready':False,'battery_selected':False,
 'pcb_modified':False,'scope':'Power conservation feasibility and charge-protocol clarification; no actual SoC/SD/PCM/transient load bound',
 'prior_manifests_checked':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({'status':m['status'],'files':len(m['files']),'prior_manifests_checked':prior},indent=2))
