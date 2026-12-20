"""Expose missing exact parts/doc links in the native integrated BOM.
Presence of a part number or URL is not procurement/electrical qualification.
"""
from pathlib import Path
import csv,json,hashlib,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stm32-jack25/system'
source=OUT/'bom-draft.csv';rows=list(csv.DictReader(source.open()))
xml=ET.parse(OUT/'system.net').getroot();components={c.get('ref'):c for c in xml.findall('./components/comp')}
missing_mpn=[];missing_document=[];evidence=[]
for row in rows:
    ref=row['Reference'];c=components[ref]
    assert c.findtext('value')==row['Value']
    datasheet=c.findtext('datasheet','').strip()
    mpn=bool(row['MPN'].strip());doc=datasheet.startswith(('https://','http://'))
    if not mpn:missing_mpn.append(ref)
    if not doc:missing_document.append(ref)
    evidence.append(dict(**row,Datasheet=datasheet,MPN_present=mpn,Datasheet_URL_present=doc))
with (OUT/'component-evidence.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(evidence[0]));w.writeheader();w.writerows(evidence)
report=dict(status='BOM_EVIDENCE_GAPS_EXPOSED',BOM_rows=len(rows),
    board_components=sum(r['on_board']=='yes' for r in rows),
    off_board_components=[r['Reference'] for r in rows if r['on_board']=='no'],
    missing_exact_MPN=missing_mpn,missing_direct_datasheet_URL=missing_document,
    limits=['Nonempty MPN/URL does not prove a correct datasheet, RF unit sale, stock or qualification',
            'Battery, microSD media, mating harness and case/retainers/fasteners are additional assembly items',
            'Board netlist and native footprints do not qualify electrical, mechanical or manufacturing behavior'],
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),source,OUT/'system.net']})
(OUT/'bom-open-items.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(BOM_rows=len(rows),missing_MPN=len(missing_mpn),missing_datasheet_URL=len(missing_document)),indent=2))
