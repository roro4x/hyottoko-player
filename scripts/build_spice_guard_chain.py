"""Exploratory CE chain: actual resistors, TI models, G01 surrogate for G25.

This intentionally does not claim to validate fixed-G25 startup or corners.
Original downloaded libraries remain byte-preserved.
"""
from pathlib import Path
import hashlib,json,re
from sexp import loads,child,children

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
original=ROOT/'simulation/vendor/tps3808/original/SLIM038A/TPS3808G01_PSPICE_TRANS/TPS3808G01_TRANS.lib'
lines=original.read_bytes().decode('cp1252').splitlines(keepends=True)
errors=[x for x in lines if x.startswith('+ERROR=')]
assert len(errors)==9 and all(re.search(r'ERROR\((1|0\.7|0\.3)==0,',x) for x in errors)
caps=[];out=[]
for line in lines:
 if line.startswith('+ERROR='):continue
 if re.match(r'^C\S+\s',line) and ' Cbreak ' in line:
  caps.append(line);line=line.replace(' Cbreak ',' ')
 if line.lower().startswith('.model cbreak cap '):
  assert line.strip().lower()=='.model cbreak cap c=1';continue
 out.append(line)
assert len(caps)==10
derived=ROOT/'simulation/models/TPS3808G01_ngspice.lib'
derived.write_bytes(''.join(out).encode('cp1252'))
derived.with_suffix('.json').write_text(json.dumps({
 'scope':'Compatibility derivative of TI G01 model, NOT a G25 vendor model',
 'removed_diagnostics':errors,'capacitor_instance_changes':caps,
 'reason':'Remove nine unused EDUMMY ERROR() diagnostics with constant false tests. Replace ten unity Cbreak CAP model references with identical nominal capacitors; omit unity CAP declaration. No nominal electrical values changed.',
 'original_sha256':sha(original),'derived_sha256':sha(derived),
 'generator_sha256':sha(Path(__file__))},indent=2)+'\n')
for name,model in [('tps3808-g01-reference',original),('tps3808-g01-compatible',derived)]:
 (ROOT/f'simulation/decks/{name}.cir').write_text(
  f'TI TPS3808G01 CT open timing reference: {name}\n.include "{model}"\n'
  'VDD VDD 0 PWL(0 0 100u 5)\nVS SENSE 0 PWL(0 0 100u .45)\n'
  'VM MR 0 PWL(0 0 1m 0 1.001m 5 25m 5 25.001m 0 27m 0 27.001m 5)\n'
  'RPU VDD RESET 100k\nCLOAD RESET 0 50p\n'
  'X_SUP RESET MR VDD SENSE CT TPS3808G01\n'
  '.options reltol=.002 abstol=1n vntol=1u\n.tran 2u 55m 0 2u\n.end\n')

net=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
n=loads(net.read_text());cs={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')};pins={}
for g in children(child(n,'nets'),'net'):
 for node in children(g,'node'):
  pins[child(node,'ref')[1],child(node,'pin')[1]]=child(g,'name')[1]
expected={
 'U901':{'1':'TEMP_WINDOW_OK','2':'GND','3':'TEMP_HOT','4':'TEMP_COLD','5':'VBUS','6':'TEMP_WINDOW_OK'},
 'U902':{'1':'TEMP_READY','2':'GND','3':'TEMP_WINDOW_OK','5':'TEMP_REF','6':'VBUS'},
 'U904':{'2':'TEMP_READY','3':'GND','4':'TEMP_READY_FAST','5':'TEMP_REF'},
 'U903':{'2':'TEMP_READY_FAST','3':'GND','4':'CHG_DISABLE','5':'TEMP_REF'},
 'U2':{'4':'CHG_DISABLE'}}
for ref,assignment in expected.items():
 for pin,want in assignment.items():assert pins[ref,pin]==want,(ref,pin)
assert pins['U902','4'].startswith('unconnected-')
for ref,want in [('U901','TLV6710DDCR'),('U902','TPS3808G25DBVR'),('U903','SN74LVC1G06DBVR'),('U904','SN74LVC1G17DBVR')]:
 fields=child(cs[ref],'fields')
 assert any(x[0]=='field' and child(x,'name')[1]=='MPN' and x[-1]==want for x in fields[1:]),ref
models=[ROOT/'simulation/vendor/tlv6710/original/tlv6710.lib',derived,
 ROOT/'simulation/vendor/sn74lvc1g17/original/SN74LVC1G17.cir',
 ROOT/'simulation/vendor/sn74lvc1g06/original/SN74LVC1G06.cir']
text='Rev C exploratory CE chain, G01 surrogate, ideal reference; NOT full G25 validation\n'
text+=''.join(f'.include "{p}"\n' for p in models)
text+='V_USB VBUS 0 PWL(0 0 100u 5)\nV_REF TEMP_REF 0 PWL(0 0 100u 2.5)\n'
for ref in [f'R{i}' for i in range(901,910)]+[f'C{i}' for i in range(901,906)]:
 value=child(cs[ref],'value')[1].split()[0]
 text+=f'{ref} {pins[ref,"1"]} {pins[ref,"2"]} {value}\n'
text+='''V_RNTC RNTC 0 PWL(0 10000 35m 10000 35.00001m 27700 40m 27700 40.00001m 4908.929 45m 4908.929 45.00001m .01 50m .01 50.00001m 1e12 55m 1e12 55.00001m 10000)
B_NTC GUARD_NTC GND I={V(GUARD_NTC,GND)/V(RNTC)}
X_U901 TEMP_HOT TEMP_COLD VBUS GND TEMP_WINDOW_OK TEMP_WINDOW_OK TLV6710
* Surrogate: nominal G25 trip scaled to adjustable G01 input.
* G01 hysteresis, transistor startup and threshold tolerances are not G25.
E_SENSE SENSE_SURROGATE 0 TEMP_REF 0 0.1738197424892704
R_SENSE_LOAD TEMP_REF GND 4Meg
X_U902_SURROGATE TEMP_READY TEMP_WINDOW_OK VBUS SENSE_SURROGATE CT_OPEN TPS3808G01
X_U904 TEMP_READY_FAST TEMP_READY TEMP_REF GND SN74LVC1G17
X_U903 CHG_DISABLE TEMP_READY_FAST TEMP_REF GND SN74LVC1G06
* BQ24074 CE input proxy: assumed 10pF plus 1uA sink, NOT charger model.
C_CE_ASSUMED CHG_DISABLE GND 10p
I_CE_ASSUMED CHG_DISABLE GND 1u
.options reltol=.002 abstol=1n vntol=1u
.tran 2u 90m 0 2u
.end
'''
deck=ROOT/'simulation/decks/rev-c-guard-chain-surrogate.cir';deck.write_text(text)
metadata={'scope':'Actual Rev C R901..909/C901..905, unmodified TI TLV6710 and LVC models; adapted G01 surrogate for G25; ideal rails and CE load proxy',
 'design_ready':False,'surrogate_part':'TPS3808G01 with SENSE scaled by 0.405/2.33; hardware remains TPS3808G25',
 'limitations':['Ideal TEMP_REF ignores LM4040 dynamics, reference collapse and current headroom',
 'G01 hysteresis 1.5% typical/3% max differs from fixed version 1%/2.5%; no equivalence claim',
 'No guaranteed startup, supply dropout, part tolerances, PCB, NTC thermal lag or BQ24074 charge-current simulation',
 'CE input proxy uses assumed 10pF and 1uA sink; no vendor BQ24074 model'],
 'cases_ms':[['room',0,35],['cold',35,40],['hot',40,45],['short',45,50],['open',50,55],['room_recovery',55,90]],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),net,original,*models,deck]}}
deck.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n')
fine=deck.with_name('rev-c-guard-chain-surrogate-fine.cir')
fine.write_text(text.replace('.tran 2u 90m 0 2u','.tran 500n 90m 0 500n'))
fine_metadata={**metadata,'maximum_step_s':500e-9,
 'source_sha256':{**metadata['source_sha256'],str(fine.relative_to(ROOT)):sha(fine)}}
fine.with_suffix('.json').write_text(json.dumps(fine_metadata,indent=2)+'\n')
print('Built exploratory chain; G25 remains an explicitly unvalidated surrogate')
