"""Fresh native wiring audit plus independent manufacturer truth-table replay."""
from pathlib import Path
from itertools import product
import csv,json,hashlib,xml.etree.ElementTree as ET
import pcbnew as k

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25/system-passives'
OUT=BASE.with_name('system-guard')

def parse(path):
    xml=ET.parse(path).getroot();parts={c.get('ref'):c for c in xml.findall('./components/comp')}
    pins={}
    for net in xml.findall('./nets/net'):
        for node in net.findall('node'):
            key=(node.get('ref'),node.get('pin'));assert key not in pins
            pins[key]=net.get('name')
    return parts,pins

old,previous=parse(BASE/'system.net');parts,pins=parse(OUT/'system.net')
newrefs={'U905','U906','R910','R911','C906','C907','C908'}
assert set(parts)==set(old)|newrefs
assert {key:value for key,value in pins.items() if key[0] in old and key!=('U903','2')}=={
    key:value for key,value in previous.items() if key!=('U903','2')}
assert previous['U903','2']=='TEMP_READY_FAST'
assert pins['U903','2']=='GUARD_CHARGE_ALLOWED'

anchors={
 'U905':{'1':'TEMP_READY_FAST','2':'GND','3':'GND','4':'GUARD_CHARGE_ALLOWED','5':'TEMP_REF','6':'CHARGE_INHIBIT'},
 'U906':{'1':'TEMP_REF','2':'GND','3':'TEMP_READY_FAST','4':'TEMPERATURE_OK','5':'TEMP_REF','6':'+3V3'},
 'R910':{'1':'CHARGE_INHIBIT','2':'GND'},'R911':{'1':'TEMPERATURE_OK','2':'GND'},
 'C906':{'1':'TEMP_REF','2':'GND'},'C907':{'1':'TEMP_REF','2':'GND'},'C908':{'1':'+3V3','2':'GND'},
 'U101':{'33':'TEMPERATURE_OK','34':'CHARGE_INHIBIT'},
 'U903':{'2':'GUARD_CHARGE_ALLOWED','3':'GND','4':'CHG_DISABLE','5':'TEMP_REF'},'U2':{'4':'CHG_DISABLE'}}
for ref,rows in anchors.items():
    for pin,net in rows.items():assert pins[ref,pin]==net,(ref,pin,net,pins.get((ref,pin)))

# Table1, TI SCES416N p8. Key order is In2,In1,In0, not package pin order.
truth={(0,0,0):0,(0,0,1):0,(0,1,0):1,(0,1,1):1,
       (1,0,0):0,(1,0,1):1,(1,1,0):0,(1,1,1):1}
states=[]
for ref_power,mcu_power,ready,command in product([0,1],[0,1],[0,1],['low','high','reset_hiz']):
    inhibit=int(command=='high' and mcu_power)
    nets={'GND':0,'TEMP_READY_FAST':ready,'CHARGE_INHIBIT':inhibit}
    pattern=tuple(nets[pins['U905',pin]] for pin in ['6','1','3'])
    allowed=truth[pattern] if ref_power else 0
    # U903 unpowered is open drain high-Z; with VBUS present its CE pull-up
    # inhibits. No intermediate analog supply voltages are modelled here.
    ce_high=not allowed
    telemetry=ready if ref_power and mcu_power else 0
    assert allowed==(bool(ref_power) and bool(ready) and not inhibit)
    if not ready:assert ce_high
    if not mcu_power and ref_power:assert allowed==ready
    if inhibit:assert ce_high
    states.append(dict(reference_valid=ref_power,mcu_power=mcu_power,
                       raw_ready=ready,mcu_command=command,effective_inhibit=inhibit,
                       CE_high=bool(ce_high),temperature_ok=telemetry))
assert len(states)==24

erc=json.loads((OUT/'erc.json').read_text())
violations=[v for s in erc['sheets'] for v in s['violations']];assert not violations,violations
rows=list(csv.DictReader((OUT/'bom-draft.csv').open()));evidence=[]
for row in rows:
    c=parts[row['Reference']];fields={f.get('name'):f.text for f in c.findall('./fields/field')}
    assert row['MPN'] and fields['MPN']==row['MPN']
    assert row['Value']==c.findtext('value') and row['Footprint']==c.findtext('footprint','')
    doc=c.findtext('datasheet','');assert doc.startswith(('https://','http://'))
    evidence.append(dict(**row,Datasheet=doc))
with (OUT/'component-evidence.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(evidence[0]));w.writeheader();w.writerows(evidence)
standard=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints');loaded=0
for ref,c in parts.items():
    if any(p.get('name')=='exclude_from_board' for p in c.findall('property')):continue
    lib,name=c.findtext('footprint').split(':')
    folder=OUT/'libraries'/(lib+'.pretty') if lib in ['Hyottoko','HyottokoAlps'] else standard/(lib+'.pretty')
    fp=k.FootprintLoad(str(folder),name);assert fp is not None,(ref,name)
    padnums={p.GetNumber() for p in fp.Pads() if p.GetNumber()}
    assert {pin for r,pin in pins if r==ref}<=padnums,(ref,padnums)
    loaded+=1
report=dict(status='NATIVE_GUARD_INTERFACE_AND_TRUTH_TABLE_PASS',design_ready=False,
            components=len(parts),BOM_rows=len(rows),native_footprints_loaded=loaded,
            unchanged_parent_pin_memberships=len(previous)-1,
            intentionally_rewired_parent_pin='U903.2',new_components=sorted(newrefs),
            independent_anchor_pins=sum(len(p) for p in anchors.values()),
            ERC_errors=0,ERC_warnings=0,valid_or_grounded_power_logic_states=len(states),states=states,
            scope='Static digital states and wiring only; no analog power-ramp or full charger qualification',
            sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),BASE/'system.net',OUT/'system.net',OUT/'erc.json',OUT/'bom-draft.csv']})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
pinmap=json.loads((ROOT/'hardware/stm32-jack25/system/connected-pinmap.json').read_text())
for item in pinmap['assignments']:
    item['net']=pins['U101',item['pin']]
    item['native_members']=[dict(ref=r,pin=p) for (r,p),net in sorted(pins.items()) if net==item['net']]
    item['single_pin_net']=len(item['native_members'])==1
    if item['port']=='PB12':item['function']='GPIO input, no internal pull; isolated temperature-ready telemetry'
    if item['port']=='PB13':item['function']='GPIO push-pull output, active HIGH charging inhibit; external10k default LOW'
pinmap['open_interfaces']=[]
pinmap['scope']='Actual native MCU pinmap; guard logic has static checks, analog power transitions remain open'
pinmap['sha256']={str((OUT/'system.net').relative_to(ROOT)):hashlib.sha256((OUT/'system.net').read_bytes()).hexdigest()}
(OUT/'connected-pinmap.json').write_text(json.dumps(pinmap,indent=2)+'\n')
print(json.dumps({key:value for key,value in report.items() if key not in ['states','sha256']},indent=2))
