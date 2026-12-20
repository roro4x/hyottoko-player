"""Check native KiCad netlist against audio design safety/connection contracts.

Export audio.net with kicad-cli before running. This validates the generated
artifact, not only the generator's connectivity.json. It is not a bench test.
"""
from pathlib import Path
import json, hashlib, math
from sexp import loads, children, child

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/blocks/audio'
netlist=loads((OUT/'audio.net').read_text())
nets={}
for net in children(child(netlist,'nets'),'net'):
    name=child(net,'name')[1]
    for node in children(net,'node'):
        key=(str(child(node,'ref')[1]),str(child(node,'pin')[1]))
        assert key not in nets,('Pin appears on two nets',key)
        nets[key]=name
checks=[]
def same(ref,pin,net):
    actual=nets[(ref,str(pin))]
    assert actual==net,(ref,pin,actual,net)
    checks.append(f'{ref}.{pin}={net}')
def nc(ref,pin):
    actual=nets.get((ref,str(pin)))
    assert actual is None or actual.startswith('unconnected-'),(ref,pin,actual)
    checks.append(f'{ref}.{pin}=NC')
# TI SLAS649C, pp4-6. Deliberately separate supply/ground/charge-pump
# contracts from the library generator; a switched polarity here is critical.
for pin in [1,2,11,16,21,37,41]:same('U201',pin,'GND')
for pin in [29,32,39,40]:same('U201',pin,'+1V8_AUDIO')
for pin in [10,30]:same('U201',pin,'+3V3')
for pin in [17,18,19,20,24,25]:same('U201',pin,'AUDIO_ANALOG_UNUSED')
for pin,net in [(3,'AUDIO_RESET_N'),(4,'AUDIO_GPIO_UNUSED'),(5,'GND'),
 (6,'I2S_BCLK'),(7,'I2S_LRCLK'),(8,'I2S_DOUT'),(12,'GND'),
 (13,'I2C_SCL'),(14,'I2C_SDA'),(22,'AUDIO_REF'),(28,'HP_SENSE'),
 (31,'HP_L'),(33,'HP_R'),(35,'AUDIO_VNEG'),(36,'AUDIO_FLY_N'),(38,'AUDIO_FLY_P')]:same('U201',pin,net)
for pin in [9,15,23,26,27,34]:nc('U201',pin)
# TI TPS7A20 DBV, p4, plus FLY/HOLD/REF caps and Kelvin return.
for pin,net in [(1,'+3V3'),(2,'GND'),(3,'+3V3'),(5,'+1V8_AUDIO')]:same('U202',pin,net)
nc('U202',4)
# Nexperia pin table: line1=1, line2=2, common return=3. Both paths bipolar.
for pin,net in [(1,'HP_L'),(2,'HP_R'),(3,'GND')]:same('D201',pin,net)
for ref,p1,p2 in [('C210','AUDIO_FLY_P','AUDIO_FLY_N'),
 ('C211','AUDIO_VNEG','GND'),('C212','AUDIO_REF','GND'),
 ('C213','AUDIO_ANALOG_UNUSED','GND'),('R201','HP_RETURN','GND'),
 ('R202','HP_SENSE','HP_RETURN'),('R203','AUDIO_RESET_N','GND')]:
    same(ref,1,p1);same(ref,2,p2)

fp=loads((OUT/'libraries/Hyottoko.pretty/WQFN_TI_RSB0040B.kicad_mod').read_text())
pads=children(fp,'pad');numbered={str(p[1]):p for p in pads if p[1]}
assert len(numbered)==41
assert set(numbered)=={str(i) for i in range(1,42)}
for n in range(1,41):
    p=numbered[str(n)];s=child(p,'size');at=child(p,'at')
    assert [float(v) for v in s[1:]]==[.6,.2]
    side=(n-1)//10;v=round(-1.8+((n-1)%10)*.4,4)
    expected=[(-2.4,v,0),(v,2.4,90),(2.4,-v,0),(-v,-2.4,90)][side]
    assert all(math.isclose(float(a),b,abs_tol=1e-9) for a,b in zip(at[1:],expected))
assert [float(v) for v in child(numbered['41'],'size')[1:]]==[3.5,3.5]
paste=[p for p in pads if not p[1]]
assert len(paste)==16
coverage=16*.55*.55/(3.5*3.5)
assert .39<coverage<.40
report={'status':'PASS','scope':'Native exported netlist and TI RSB0040B pad geometry; not functional verification',
 'pin_contracts_checked':len(checks),'contracts':checks,'numbered_footprint_pads':41,
 'paste_windows':16,'nominal_square_paste_area_fraction':round(coverage,6),
 'paste_note':'Rounded corners reduce actual aperture area slightly; TI example uses approximately 40%.',
 'netlist_sha256':hashlib.sha256((OUT/'audio.net').read_bytes()).hexdigest(),
 'limitations':['Standalone sheet has no MCU/jack; TVS board qualification pending','Passives exact MPN/DC-bias not qualified',
 'No board routing, power sequencing measurements, thermal or audio measurements']}
(OUT/'connection-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(f'PASS: {len(checks)} pin contracts, 41 numbered pads, 16 paste windows.')
