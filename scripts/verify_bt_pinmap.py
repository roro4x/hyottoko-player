"""Compare Bluetooth firmware GPIO header, netlist, and vendor module pin names."""
from pathlib import Path
import json,re,hashlib
from sexp import loads,children,child
r=Path(__file__).resolve().parents[1]
c=json.loads((r/'config/bluetooth-pinmap.json').read_text())
header=(r/'firmware/bluetooth/main/board_pins.h').read_text()
macros={n:int(v) for n,v in re.findall(r'^#define HYOTTOKO_(\w+) (\d+)$',header,re.M)}
netlist=loads((r/'hardware/rev-c/reports/hyottoko-bt-rev-c.net').read_text())
nets={}
for net in children(child(netlist,'nets'),'net'):
 for node in children(net,'node'):
  if child(node,'ref')[1]=='U1':nets[child(node,'pin')[1]]=child(net,'name')[1]
symbols=loads((r/'hardware/rev-c/libraries/Espressif.kicad_sym').read_text())
symbol=next(s for s in children(symbols,'symbol') if s[1]=='ESP32-MINI-1')
pins={child(p,'number')[1]:child(p,'name')[1] for sub in children(symbol,'symbol') for p in children(sub,'pin')}
errors=[]
for b in c['bindings']:
 if macros.get(b['name'])!=b['gpio']:errors.append('Header mismatch '+b['name'])
 if nets.get(b['pad'])!=b['net']:errors.append('Netlist mismatch '+b['name'])
 if not re.search(r'GPIO'+str(b['gpio'])+r'(?:/|$)',pins[b['pad']]):errors.append('Vendor pin mismatch '+b['name'])
 if b['name'].startswith('KEY_') and b['gpio'] in c['boot_strap_gpio']:errors.append('Key uses strap')
if len({b['gpio'] for b in c['bindings']})!=len(c['bindings']):errors.append('Duplicate GPIO')
report={'status':'FAIL' if errors else 'PASS','bindings_checked':len(c['bindings']),
 'errors':errors,'scope':'GPIO/net/pad consistency; no electrical or hardware execution proof',
 'input_only_require_external_pull':c['input_only_external_pull']}
(r/'hardware/rev-c/reports/gpio-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));raise SystemExit(bool(errors))
