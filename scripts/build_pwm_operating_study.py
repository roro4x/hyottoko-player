"""Low input, light load and a tighter paired solve for the current hardware mode."""
from pathlib import Path
import json,hashlib
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/pwm-operating-study';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for rel in ['hardware/pwm-draft/artifact-manifest.json','simulation/power-mode-diagnostic/artifact-manifest.json']:
 m=json.loads((ROOT/rel).read_text())
 for p,h in m['files'].items():assert sha(ROOT/p)==h,p
net=ROOT/'hardware/pwm-draft/hyottoko-player-draft.net';t=loads(net.read_text());pins={(child(p,'ref')[1],child(p,'pin')[1]):child(n,'name')[1] for n in children(child(t,'nets'),'net') for p in children(n,'node')}
assert [pins['U3',str(i)] for i in range(1,12)]==['+3V3','SW_L2','GND','SW_L1','VSYS','REG_EN','VSYS','REG_VINA','GND','+3V3','GND']
rows=[]
for name,vin,low,high,tight in [('low-input',2.75,.2,.5,False),('tight-reference',3.,.2,.5,True),('light-load',4.2,.01,.2,False)]:
 source=ROOT/('simulation/power-mode-diagnostic/vin'+('4p2' if vin==4.2 else '3p0')+'-forced_PWM.cir');s=source.read_text()
 assert 'X_U3 EN OUT L1 L2 VSYS VSYS OUT 0 VINA 0 0 TPS63031_TRANS' in s
 s=s.replace('V_BAT BAT 0 '+('4.2' if vin==4.2 else '3.0'),'V_BAT BAT 0 '+str(vin))
 load='V_LOAD LOAD_COMMAND 0 PWL(0 .2 500u .2 501u .5 700u .5 701u .2)'
 assert load in s;s=s.replace(load,f'V_LOAD LOAD_COMMAND 0 PWL(0 {low} 500u {low} 501u {high} 700u {high} 701u {low})')
 if tight:s=s.replace('reltol=.002 abstol=1n vntol=1u','reltol=.0002 abstol=100p vntol=100n').replace('.tran 50n .9m 0 50n','.tran 10n .9m 0 10n')
 target=OUT/(name+'.cir');target.write_text(s)
 rows.append({'name':name,'vin_v_scenario':vin,'source_R_ohm_scenario':.25,'load_low_a_scenario':low,'load_high_a_scenario':high,
  'tight_settings':tight,'deck':str(target.relative_to(ROOT)),'parent_deck':str(source.relative_to(ROOT))})
r={'design_ready':False,'cases':rows,'native_mode':'U3.7=U3.5=VSYS; fixed frequency',
 'scope':['Isolated unchanged TI typical model, ideal terminal source and enable, inherited lumped effective capacitor scenarios',
 '2.75V is a terminal-voltage scenario; no particular cell/protection, SOC, swelling or discharge curve implied',
 'Light-load source current is not a qualified Iq or efficiency measurement; controlled internal sources may not conserve external-port power',
 'No full BQ24074/USB/PCM or PCB parasitic, thermal or RF qualification'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),net,ROOT/'hardware/pwm-draft/artifact-manifest.json',*[ROOT/x['parent_deck'] for x in rows]]},
 'artifact_sha256':{x['deck']:sha(ROOT/x['deck']) for x in rows}}
(OUT/'native-input.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(rows,indent=2))
