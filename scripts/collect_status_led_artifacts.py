"""Bind the chosen LED's procurement, ECAD and bounding CAD evidence."""
from pathlib import Path
import csv,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=ROOT/'docs/research/sources/status-led.json';data=json.loads(source.read_text())
paths=[source,ROOT/data['offer']['proof'],Path(__file__),ROOT/'scripts/build_bluetooth_revision.py',
 ROOT/'scripts/status_led.py',ROOT/'docs/research/status-led-2026-10-22.md',
 ROOT/'hardware/rev-c/bom-draft.csv',ROOT/'hardware/rev-c/connectivity.json',
 ROOT/'hardware/rev-c/storage_controls.kicad_sch',ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.pdf',
 ROOT/'mechanical/components/status-led/KP1608SURC-max-body.FCStd',
 ROOT/'mechanical/components/status-led/KP1608SURC-max-body.step',
 ROOT/'mechanical/components/status-led/README.md']
for doc in data['documents']:
 p=ROOT/doc['path'];assert sha(p)==doc['sha256'];paths.append(p)
reports=[('hardware/rev-c/reports/status-led-check.json','LED_LANDS_NETS_AND_CURRENT_LIMIT_PASS'),
 ('mechanical/components/status-led/envelope-check.json','MAXIMUM_BODY_ENVELOPE_RELOAD_PASS'),
 ('hardware/reports/bluetooth-mechanical-budget.json','preliminary common-plane study; NOT qualified')]
for rel,expected in reports:
 p=ROOT/rel;report=json.loads(p.read_text());assert report['status']==expected;paths.append(p)
 for name,want in report['source_sha256'].items():
  q=ROOT/name;assert sha(q)==want,(rel,name);paths.append(q)
 if 'step_sha256' in report:assert sha(ROOT/'mechanical/components/status-led/KP1608SURC-max-body.step')==report['step_sha256']
rows=list(csv.DictReader((ROOT/'hardware/rev-c/bom-draft.csv').open()))
assert next(p for p in rows if p['reference']=='D1')['mpn']=='KP-1608SURC'
missing=[p['reference'] for p in rows if not p['mpn']];assert missing==[],missing
assembly=ROOT/'hardware/rev-c/battery-assembly-bom-draft.csv';paths.append(assembly)
external_missing=[p['reference'] for p in csv.DictReader(assembly.open()) if not p['mpn']]
assert external_missing==['BT1'],external_missing
manifest={'status':'LED_SOURCE_ECAD_BODY_ENVELOPE_INTEGRITY_PASS','design_ready':False,'hardware_tested':False,
 'remaining_bom_missing_mpns':missing,'external_assembly_missing_mpns':external_missing,'limits':['No optical-path/visibility proof','No exact vendor CAD attached to PCB; separate conservative body envelope only','Whole board/case and system simulation incomplete'],
 'files_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
(ROOT/'hardware/rev-c/reports/status-led-artifacts.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files_sha256']),'remaining_bom_missing_mpns':missing,'external_assembly_missing_mpns':external_missing,'design_ready':False},indent=2))
