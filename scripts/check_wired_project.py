"""Validate ALL assigned/NC pins in the native hierarchical Rev B netlist.

Cross-sheet connections are checked against source block contracts. GPIO pin
numbers are additionally checked against the installed native RP2354A symbol.
Does not certify circuit behavior, footprints, sourcing or mechanics.
"""
from pathlib import Path
import hashlib,json,re
from sexp import loads,child,children
from native_schematic import native
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/rev-b'
netlist=loads((OUT/'wired.net').read_text());actual={}
for net in children(child(netlist,'nets'),'net'):
    name=str(child(net,'name')[1])
    for node in children(net,'node'):
        key=(str(child(node,'ref')[1]),str(child(node,'pin')[1]))
        assert key not in actual,('Duplicate net pin',key)
        actual[key]=name
expected=[]
for file in [ROOT/'hardware/blocks/controller/connectivity.json',ROOT/'hardware/blocks/audio/connectivity.json']:
    expected.extend(p for p in json.loads(file.read_text()) if not p['reference'].startswith('#'))
legacy=json.loads((ROOT/'hardware/rev-a/connectivity.json').read_text())
expected.extend(p for p in legacy if p['sheet'] in ['power','storage_controls'] and not p['reference'].startswith('#'))
checks=0;connected=0;nc=0
for part in expected:
    ref=part['reference']
    for pin,want in part['pins'].items():
        got=actual.get((ref,str(pin)));checks+=1
        if want is None:
            assert got is None or got.startswith('unconnected-'),(ref,pin,'wanted NC',got)
            nc+=1
        else:
            assert got==want,(ref,pin,want,got);connected+=1

pm=json.loads((ROOT/'config/wired-pinmap.json').read_text())
by_gpio={p['gpio']:p for p in pm['pins']}
source=native('MCU_RaspberryPi','RP2354A')
pins={str(child(p,'number')[1]):str(child(p,'name')[1]) for sub in children(source,'symbol') for p in children(sub,'pin')}
assert len(pins)==61
for pin,name in pins.items():
    m=re.match(r'GPIO(\d+)',name)
    if m:
        gpio=int(m[1]);want=by_gpio.get(gpio,{}).get('net');got=actual.get(('U101',pin))
        assert (got==want) if want else (got is None or got.startswith('unconnected-')),(pin,gpio,want,got)
header=(ROOT/'firmware/bringup/hyottoko_pinmap.h').read_text()
for p in pm['pins']:assert re.search(rf'^#define HYOTTOKO_{p["macro"]}_PIN {p["gpio"]}$',header,re.M)
assert by_gpio[0]['net']=='I2C_SDA' and by_gpio[1]['net']=='I2C_SCL'
assert by_gpio[10]['net']=='SD_SCK_MCU' and by_gpio[11]['net']=='SD_MOSI_MCU' and by_gpio[12]['net']=='SD_MISO'
assert by_gpio[16]['net']=='UART_TX' and by_gpio[17]['net']=='UART_RX'
# Specific safety/architecture checks independent of drawing placement.
assert actual['L101','1']=='+1V1_CORE' and actual['L101','2']=='MCU_LX'
assert actual['U101','54']=='+3V3' # stacked flash requires 2.7..3.6V
assert actual['U101','46']=='MCU_VREG_A'
assert actual['U101','50']=='+1V1_CORE'
assert actual['Q101','3']=='VBAT_SENSE_SW' and actual['Q102','2']=='GND'
assert actual['R111','2']=='GND' and actual['R112','1']=='+3V3'
assert actual['D201','1']=='HP_L' and actual['D201','2']=='HP_R' and actual['D201','3']=='GND'
comps=children(child(netlist,'components'),'comp')
assert {str(child(c,'ref')[1]) for c in comps}=={p['reference'] for p in expected},'Unexpected/missing component in hierarchical export'
values=[str(child(c,'value')[1]) for c in comps]
assert not any('ESP32' in v or 'PAIR' in v for v in values),'Legacy BT component/control retained'
erc=json.loads((OUT/'erc.json').read_text());violations=[v for s in erc['sheets'] for v in s['violations']]
errors=[v for v in violations if v['severity']=='error'];assert not errors,errors
assert not violations,violations
missing=[]
for c in comps:
    f=child(c,'footprint')
    if not f or not f[1]:missing.append(str(child(c,'ref')[1]))
report={'status':'PASS','scope':'Hierarchical native netlist and all source-block pin contracts, NOT fabrication readiness',
 'pin_contracts_checked':checks,'connected_pins':connected,'intended_nc_pins':nc,
 'gpio_assignments_checked':len(pm['pins']),'mcu_pin_identities':len(pins),
 'erc_errors':0,'erc_warnings':0,'warnings':'Jack still absent; ERC silence after TVS connection does not prove headphone interface complete',
 'missing_footprints':missing,'netlist_sha256':hashlib.sha256((OUT/'wired.net').read_bytes()).hexdigest(),
 'design_ready':False,'release_gates':['Exact MPNs and RF procurement','Jack/ESD/power protection and battery qualification',
 'Footprint completion and PCB routing','Firmware integration and board tests','Fully enclosed 4.9mm FDM case']}
(OUT/'connection-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(f'PASS: {checks} pin contracts ({connected} connected, {nc} NC), 23 GPIO, ERC 0 errors / 0 warnings. Jack still absent.')
print('Missing footprints:',', '.join(missing))
