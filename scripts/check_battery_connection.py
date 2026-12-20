"""Check actual connector pads/nets and explicit external battery BOM limits.
Run with bundled KiCad Python. Does not qualify crimps, battery or enclosure.
"""
from pathlib import Path
import csv, hashlib, json
import pcbnew as k
from sexp import loads, child, children
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'docs/research/sources/battery-connection/selection.json'
data=json.loads(source.read_text())
net=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
tree=loads(net.read_text())
component=next(c for c in children(child(tree,'components'),'comp') if child(c,'ref')[1]=='J2')
assert child(component,'footprint')[1]==data['footprint']
fields={child(f,'name')[1]:f[-1] for f in children(child(component,'fields'),'field')}
assert fields['MPN']==data['header_mpn']
expected={'1':'VBAT_PROTECTED','2':'GND'}
actual={}
for group in children(child(tree,'nets'),'net'):
    for node in children(group,'node'):
        if child(node,'ref')[1]=='J2':actual[child(node,'pin')[1]]=child(group,'name')[1]
assert actual==expected,actual
board_path=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
board=k.LoadBoard(str(board_path))
fp=next(f for f in board.GetFootprints() if f.GetReference()=='J2')
assert fp.GetFPID().GetLibItemName()==data['footprint'].split(':')[1]
pads=list(fp.Pads());assert len(pads)==4
assert {p.GetNumber():p.GetNetname() for p in pads if p.GetNumber()!='MP'}==expected
assert len([p for p in pads if p.GetNumber()=='MP' and p.GetNetCode()==0])==2
assembly=ROOT/'hardware/rev-c/battery-assembly-bom-draft.csv'
rows=list(csv.DictReader(assembly.open()))
assert [r['reference'] for r in rows if not r['mpn']]==['BT1']
for offer in data['offers']:
    row=next(r for r in rows if r['reference']==offer['reference'])
    assert row['mpn']==offer['mpn'] and int(row['quantity'])==offer['fitted_quantity']
assert sum(o['purchase_cost_rub'] for o in data['offers'])==536
paths=[Path(__file__),source,net,board_path,assembly,ROOT/'scripts/battery_connection.py']
paths += [ROOT/o['proof'] for o in data['offers']]
for doc in data['documents']:
    p=ROOT/doc['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==doc['sha256'];paths.append(p)
report={'status':'JST_ACH_PAD_NET_AND_ASSEMBLY_BOM_PASS','design_ready':False,
 'electrical_pads':expected,'physical_retention_pads':2,'external_battery_mpn_open':True,
 'nominal_mated_height_mm':1.4,'maximum_mated_height_qualified':False,
 'wire_and_crimp_qualified':False,'enclosure_fit_qualified':False,
 'purchase_cost_rub_excluding_battery_crimp_shipping':536,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(ROOT/'hardware/rev-c/reports/battery-connection-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(report['status'],'; BT1, crimp and complete closed case remain unqualified')
