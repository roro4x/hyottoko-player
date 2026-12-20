"""Native XML netlist + footprint boundary checks for the new MCU core."""
from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'hardware/stm32-jack25';OUT=BASE/'controller'
source=OUT/'core.net';netlist=ET.parse(source).getroot();nets={}
for net in netlist.findall('./nets/net'):
    for node in net.findall('node'):
        key=(node.attrib['ref'],node.attrib['pin']);assert key not in nets
        nets[key]=net.attrib['name']
contract=json.loads((OUT/'connectivity.json').read_text());checked=0
for pin,expected in contract['expected_mcu_pins'].items():
    actual=nets.get(('U101',pin))
    if expected is None:assert actual is None or actual.startswith('unconnected-'),(pin,actual)
    else:assert actual==expected,(pin,expected,actual)
    checked+=1
critical={('U101','5'):'HSE_IN',('U101','7'):'MCU_NRST',('U101','60'):'MCU_BOOT0',
          ('U101','58'):'I2C_SCL',('U101','59'):'I2C_SDA',('U101','26'):'AUDIO_RESET_N',
          ('U101','41'):'MCU_I2S_BCLK',('U101','42'):'MCU_I2S_LRCLK',('U101','43'):'MCU_I2S_DOUT',
          ('Y101','1'):'+3V3',('Y101','2'):'GND',('Y101','3'):'HSE_SOURCE',('Y101','4'):'+3V3',
          ('R101','1'):'HSE_SOURCE',('R101','2'):'HSE_IN',
          ('R104','1'):'+3V3',('R104','2'):'I2C_SCL',('R105','1'):'+3V3',('R105','2'):'I2C_SDA',
          ('R106','1'):'AUDIO_RESET_N',('R106','2'):'GND'}
for number,net in [(111,'I2S_BCLK'),(112,'I2S_LRCLK'),(113,'I2S_DOUT')]:
    critical[('R'+str(number),'1')]='MCU_'+net;critical[('R'+str(number),'2')]=net
for key,expected in critical.items():assert nets[key]==expected,(key,expected,nets.get(key))
lib=BASE/'libraries/Hyottoko.pretty';fp=k.FootprintLoad(str(lib),'Oscillator_Kyocera_KC3225K');assert fp
pads={p.GetNumber():p for p in fp.Pads()};assert set(pads)=={'1','2','3','4'}
for number,x,y in [('1',-1.1,.875),('2',1.1,.875),('3',1.1,-.875),('4',-1.1,-.875)]:
    p=pads[number];assert p.GetAttribute()==k.PAD_ATTRIB_SMD
    assert abs(k.ToMM(p.GetPosition().x)-x)<1e-8 and abs(k.ToMM(p.GetPosition().y)-y)<1e-8
    assert abs(k.ToMM(p.GetSize().x)-1.2)<1e-8 and abs(k.ToMM(p.GetSize().y)-.95)<1e-8
erc=json.loads((OUT/'erc.json').read_text());violations=[v for s in erc['sheets'] for v in s['violations']]
errors=[v for v in violations if v['severity']=='error'];assert not errors
assert len(violations)==20 and all(v['severity']=='warning' and v['type']=='isolated_pin_label' for v in violations)
paths=[Path(__file__),source,OUT/'connectivity.json',OUT/'erc.json',lib/'Oscillator_Kyocera_KC3225K.kicad_mod']
report=dict(status='NATIVE_CORE_NETLIST_AND_OSCILLATOR_FOOTPRINT_PASS',mcu_pins_checked=checked,
    independently_anchored_connections=len(critical),oscillator_SMT_pads=4,
    ERC_errors=0,ERC_warnings=20,warning_scope='Unjoined external interfaces; retained and not suppressed',
    full_player_schematic=False,design_ready=False,kicad_version=k.Version(),
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
(OUT/'native-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
