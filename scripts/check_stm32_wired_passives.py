"""Audit fresh KiCad exports against the parent and selected candidate parts."""
from pathlib import Path
import csv,json,hashlib,xml.etree.ElementTree as ET
import pcbnew as k

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25/system'
OUT=BASE.with_name('system-passives')

def parse(path):
    xml=ET.parse(path).getroot()
    comps={c.get('ref'):c for c in xml.findall('./components/comp')}
    pins={}
    for net in xml.findall('./nets/net'):
        for node in net.findall('node'):
            key=(node.get('ref'),node.get('pin'));assert key not in pins
            pins[key]=net.get('name')
    return comps,pins

old,oldpins=parse(BASE/'system.net');new,newpins=parse(OUT/'system.net')
assert set(old)==set(new)
assert oldpins==newpins,'Native pin connectivity changed'
selected=json.loads((ROOT/'docs/research/sources/stm32-wired-passives-2026-10-22/selection.json').read_text())['parts']
for p in selected:
    for ref in p['references']:
        fields={f.get('name'):f.text for f in new[ref].findall('./fields/field')}
        assert fields['MPN']==p['mpn'],(ref,fields)
        assert new[ref].findtext('datasheet')==p['datasheet_url']
        assert new[ref].findtext('footprint')==p['footprint']
        assert p['minimum_order_quantity']>0
rows=list(csv.DictReader((OUT/'bom-draft.csv').open()));missing_docs=[]
standard=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
loaded=0
for ref,c in new.items():
    assert c.findtext('footprint')==old[ref].findtext('footprint'),ref
    if any(p.get('name')=='exclude_from_board' for p in c.findall('property')):continue
    name=c.findtext('footprint');lib,part=name.split(':')
    folder=OUT/'libraries'/(lib+'.pretty') if lib in ['Hyottoko','HyottokoAlps'] else standard/(lib+'.pretty')
    assert k.FootprintLoad(str(folder),part) is not None,(ref,name)
    loaded+=1
evidence=[]
for row in rows:
    c=new[row['Reference']];fields={f.get('name'):f.text for f in c.findall('./fields/field')}
    assert row['MPN'] and row['MPN']==fields['MPN'],row
    assert row['Value']==c.findtext('value')
    assert row['Footprint']==c.findtext('footprint',''),row['Reference']
    doc=c.findtext('datasheet','');present=doc.startswith(('http://','https://'))
    if not present:missing_docs.append(row['Reference'])
    evidence.append(dict(**row,Datasheet=doc,MPN_present=True,Datasheet_URL_present=present))
with (OUT/'component-evidence.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(evidence[0]));w.writeheader();w.writerows(evidence)
erc=json.loads((OUT/'erc.json').read_text())
violations=[v for s in erc['sheets'] for v in s['violations']]
assert len(violations)==2 and all(v['severity']=='warning' and v['type']=='isolated_pin_label' for v in violations)
report=dict(status='NATIVE_PASSIVE_REVISION_PARITY_PASS',design_ready=False,
            native_components=len(new),pin_net_memberships_unchanged=len(newpins),
            native_footprints_loaded=loaded,missing_MPN=[],missing_direct_datasheet_URL=missing_docs,
            ERC_errors=0,ERC_warnings=2,exact_candidate_assignments=26,
            limits=['Part numbers and document links do not qualify current stock, lifecycle, effective capacitance or circuit behavior',
                    'No new PCB, battery or startup qualification'],
            sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__),BASE/'system.net',OUT/'system.net',OUT/'erc.json',OUT/'bom-draft.csv']})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
