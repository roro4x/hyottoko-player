"""All-pin native hierarchy audit plus independent end-to-end anchors.

Run with KiCad Python after fresh native XML export and ERC.
No PCB, simulation, procurement or assembly qualification is inferred.
"""
from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/stm32-jack25/system'
composition=json.loads((OUT/'composition.json').read_text())
xml=ET.parse(OUT/'system.net').getroot();actual={};members={}
for net in xml.findall('./nets/net'):
    name=net.attrib['name'];members[name]=set()
    for node in net.findall('node'):
        key=(node.attrib['ref'],node.attrib['pin']);assert key not in actual,key
        actual[key]=name;members[name].add(key)
expected={r:p for r,p in composition['expected_components'].items() if not r.startswith('#')}
components={c.attrib['ref']:c for c in xml.findall('./components/comp')}
assert set(components)==set(expected),(set(components)-set(expected),set(expected)-set(components))
assigned=nc=0
for ref,part in expected.items():
    for pin,want in part['pins'].items():
        got=actual.get((ref,pin))
        if want is None:assert got is None or got.startswith('unconnected-'),(ref,pin,want,got);nc+=1
        else:assert got==want,(ref,pin,want,got);assigned+=1
anchors=[]
def same(net,*nodes):
    for ref,pin in nodes:
        assert actual.get((ref,str(pin)))==net,(ref,pin,net,actual.get((ref,str(pin))))
        anchors.append(dict(ref=ref,pin=str(pin),net=net))
# STM32 DS11585: LQFP64 normal regulator version, SPI1 AF5, SAI1 AF13.
for source,wire,pin,codec_pin,resistor in [
    ('MCU_I2S_BCLK','I2S_BCLK','41','6','R111'),
    ('MCU_I2S_LRCLK','I2S_LRCLK','42','7','R112'),
    ('MCU_I2S_DOUT','I2S_DOUT','43','8','R113')]:
    same(source,('U101',pin),(resistor,'1'));same(wire,(resistor,'2'),('U201',codec_pin))
    assert actual[('U101',pin)]!=actual[('U201',codec_pin)] # series resistor not bypassed
same('I2C_SCL',('U101','58'),('U201','13'),('R104','2'))
same('I2C_SDA',('U101','59'),('U201','14'),('R105','2'))
same('+3V3',('R104','1'),('R105','1'),('Y101','1'),('Y101','4'))
same('AUDIO_RESET_N',('U101','26'),('U201','3'),('R106','1'))
same('GND',('R106','2'),('Y101','2'))
same('HSE_SOURCE',('Y101','3'),('R101','1'));same('HSE_IN',('R101','2'),('U101','5'))
assert not ({'R203','R205','R206'}&set(components))
# Current Same Sky drawing: ordinary TRS, 1=sleeve, 2=tip/L, 3=ring/R.
same('HP_L',('U201','31'),('J201','2'),('D201','1'))
same('HP_R',('U201','33'),('J201','3'),('D201','2'))
same('HP_RETURN',('J201','1'),('R201','1'),('R202','2'))
same('HP_SENSE',('U201','28'),('R202','1'))
same('GND',('R201','2'),('D201','3'))
for pin in ['29','32','39','40']:same('+1V8_AUDIO',('U201',pin),('U202','5'))
for pin in ['10','30']:same('+3V3',('U201',pin))
for pin in ['1','2','5','11','12','16','21','37','41']:same('GND',('U201',pin))
# SD source-side resistors remain in the circuit; active-low CS is explicit.
same('SD_SCK_MCU',('U101','21'),('R12','1'));same('SD_SCK',('R12','2'),('J5','5'))
same('SD_MOSI_MCU',('U101','23'),('R13','1'));same('SD_MOSI',('R13','2'),('J5','3'))
same('SD_MISO',('U101','22'),('J5','7'));same('SD_CS_N',('U101','20'),('J5','2'))
same('SD_DETECT_N',('U101','24'),('J5','9'));same('GND',('J5','6'),('J5','10'))
for net,pin,resistor,series,switch in [
    ('BTN_PLAY_N','37','R21','R34','SW5'),('BTN_PREV_N','38','R19','R32','SW3'),
    ('BTN_NEXT_N','39','R20','R33','SW4'),('BTN_VOL_UP_N','40','R23','R36','SW7'),
    ('BTN_VOL_DOWN_N','51','R22','R35','SW6')]:
    same(net,('U101',pin),(resistor,'2'),(series,'1'))
    assert actual[(series,'2')]==actual[(switch,'1')]==actual[(switch,'2')]
    same('GND',(switch,'3'),(switch,'4'))
same('STATUS_LED_CONTROL',('U101','52'),('R24','1'))
same('LED_ANODE',('R24','2'),('D1','2'));same('GND',('D1','1'))
# Preserve the current charger and independent guard paths. Do not claim a new
# load budget merely because the topology was copied without ERC errors.
same('VSYS',('U3','5'),('U3','7'),('U2','10'),('U2','11'))
same('CHG_DISABLE',('U2','4'),('U903','4'),('R909','2'))
same('GND',('U2','5'),('R5','2'))
same('USB_ILIM_MODE',('U2','6'),('R5','1'))
same('CHARGE_N',('U101','10'),('U2','9'),('R10','2'))
same('USB_PGOOD_N',('U101','11'),('U2','7'),('R11','2'))
same('GUARD_NTC',('TH901','1'),('J902','1'))
same('GND',('TH901','2'),('J902','2'))
same('BATTERY_ADC',('U101','8'),('R28','2'),('R29','1'),('C18','1'))
same('BATTERY_SENSE_ENABLE',('U101','9'),('Q2','1'),('R27','1'))
same('SENSE_GATE',('Q1','1'),('Q2','3'),('R26','2'))
same('VBAT_PROTECTED',('Q1','2'),('J2','1'))
same('VBAT_SENSE_SW',('Q1','3'),('R28','1'))
for net,pin in [('TEMPERATURE_OK','33'),('CHARGE_INHIBIT','34')]:
    assert members[net]=={('U101',pin)},(net,members[net])

# Every board component has a native readable footprint. This does not check
# the future PCB pad nets, manufacture, soldering, tolerances or 3D bodies.
standard=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
loaded=0;extra_pads={}
for ref,c in components.items():
    if any(p.attrib.get('name')=='exclude_from_board' for p in c.findall('property')):continue
    name=c.findtext('footprint');assert name,(ref,'missing footprint')
    library,footprint=name.split(':');folder=OUT/'libraries'/(library+'.pretty') if library in ['Hyottoko','HyottokoAlps'] else standard/(library+'.pretty')
    fp=k.FootprintLoad(str(folder),footprint);assert fp is not None,(ref,name)
    pad_numbers={p.GetNumber() for p in fp.Pads() if p.GetNumber()}
    required=set(expected[ref]['pins']);assert required<=pad_numbers,(ref,required-pad_numbers)
    if pad_numbers-required:extra_pads[ref]=sorted(pad_numbers-required)
    loaded+=1
erc=json.loads((OUT/'erc.json').read_text());violations=[v for s in erc['sheets'] for v in s['violations']]
assert len(violations)==2 and all(v['severity']=='warning' and v['type']=='isolated_pin_label' for v in violations),violations
values=[c.findtext('value','') for c in components.values()]
assert not any('ESP32' in v or 'RP235' in v or 'BM83' in v or 'pairing' in v.lower() for v in values)
sources=[Path(__file__),OUT/'system.net',OUT/'composition.json',OUT/'erc.json']
pin_source=ROOT/'hardware/stm32-jack25/interface-contract/pin-clock-contract.json'
pin_contract=json.loads(pin_source.read_text());connected=[]
for row in pin_contract['assignments']:
    item=dict(row);item['source_standalone_net']=item['net'];item['net']=actual[('U101',row['pin'])]
    item['native_members']=[dict(ref=ref,pin=pin) for ref,pin in sorted(members[item['net']])]
    item['single_pin_net']=len(item['native_members'])==1;connected.append(item)
(OUT/'connected-pinmap.json').write_text(json.dumps(dict(status='NATIVE_CONNECTED_MCU_PINMAP',assignments=connected,
    clock_source=str(pin_source.relative_to(ROOT)),open_interfaces=composition['open_interfaces'],
    scope='Pin identities and actual native net names; does not qualify circuit behavior or firmware',
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [pin_source,OUT/'system.net']}),indent=2)+'\n')
report=dict(status='NATIVE_STM32_SYSTEM_ALL_PIN_AND_END_TO_END_AUDIT_PASS',design_ready=False,
    components=len(components),native_board_footprints_loaded=loaded,
    assigned_pin_contracts_checked=assigned,intended_NC_checked=nc,
    independent_anchors=len(anchors),anchors=anchors,extra_numbered_footprint_pads=extra_pads,
    ERC_errors=0,ERC_warnings=2,open_interfaces=composition['open_interfaces'],
    scope='Integrated electrical netlist and footprint availability only; no new PCB or total power proof',
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({key:report[key] for key in ['status','components','native_board_footprints_loaded','assigned_pin_contracts_checked','intended_NC_checked','independent_anchors','ERC_errors','ERC_warnings','extra_numbered_footprint_pads']},indent=2))
