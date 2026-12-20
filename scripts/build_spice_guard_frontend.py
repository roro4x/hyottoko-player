"""Build the actual Rev C resistor front-end around the unmodified TI TLV model.
The reference is ideal and TPS3808/logic/CE are excluded, explicitly.
"""
from pathlib import Path
import json,hashlib
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
n=loads(path.read_text())
components={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')}
pins={}
for net in children(child(n,'nets'),'net'):
 for node in children(net,'node'):
  pins[child(node,'ref')[1],child(node,'pin')[1]]=child(net,'name')[1]
refs=['R902','R903','R904','R905','R906','R907']
resistors=[]
for ref in refs:
 c=components[ref];value=child(c,'value')[1].split()[0]
 resistors.append(f'{ref} {pins[ref,"1"]} {pins[ref,"2"]} {value}')
deck=ROOT/'simulation/decks/rev-c-guard-frontend.cir'
model=ROOT/'simulation/vendor/tlv6710/original/tlv6710.lib'
text='Rev C guard front-end nominal fault sequence; ideal TEMP_REF, CE path excluded\n'
text+=f'.include "{model}"\nV_USB VBUS 0 5\nV_REF TEMP_REF 0 2.5\n'
text+='\n'.join(resistors)+'\n'
text+='V_RNTC RNTC 0 PWL(0 10000 200u 10000 200.01u 27700 400u 27700 400.01u 4908.929 600u 4908.929 600.01u .01 800u .01 800.01u 1e12 1000u 1e12 1000.01u 10000)\n'
text+='B_NTC GUARD_NTC GND I={V(GUARD_NTC,GND)/V(RNTC)}\n'
text+='X_U901 TEMP_HOT TEMP_COLD VBUS GND TEMP_WINDOW_OK TEMP_WINDOW_OK TLV6710\n'
text+='.tran 100n 1200u 0 100n\n.end\n'
deck.write_text(text)
cases=[{'name':name,'start_s':start,'stop_s':start+200e-6,'expected_window_ok':good} for name,start,good in
       [('room',0,True),('cold_0c',200e-6,False),('hot_45c',400e-6,False),('probe_short',600e-6,False),('probe_open',800e-6,False),('room_recovery',1000e-6,True)]]
metadata={'cases':cases,'scope':'Nominal TLV6710 + actual resistor network only; ideal 2.5V and 5V sources, no supervisor/logic/CE/thermal lag',
 'vendor_model_modified':False,'design_ready':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),path,model,deck]}}
(ROOT/'simulation/decks/rev-c-guard-frontend.json').write_text(json.dumps(metadata,indent=2)+'\n')
print('Rev C front-end deck generated from six actual resistor values and pin nets')
