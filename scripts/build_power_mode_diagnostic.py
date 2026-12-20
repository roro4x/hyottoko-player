"""Paired PS/SYNC comparison and a tighter existing-mode run, without PCB edits."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/power-mode-diagnostic';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
source=ROOT/'simulation/power-load-step';prior=json.loads((source/'artifact-manifest.json').read_text())
for rel,h in prior['files'].items():assert sha(ROOT/rel)==h,rel
rows=[]
for vin,mode,tight in [(3.,'forced_PWM',False),(4.2,'forced_PWM',False),(4.2,'power_save',True)]:
 parent=source/('vin'+str(vin).replace('.','p')+'-effective-bounded.cir')
 s=parent.read_text();old='X_U3 EN OUT L1 L2 0 VSYS OUT 0 VINA 0 0 TPS63031_TRANS'
 assert s.count(old)==1
 if mode=='forced_PWM':s=s.replace(old,'X_U3 EN OUT L1 L2 VSYS VSYS OUT 0 VINA 0 0 TPS63031_TRANS')
 if tight:
  s=s.replace('reltol=.002 abstol=1n vntol=1u','reltol=.0002 abstol=100p vntol=100n')
  s=s.replace('.tran 50n .9m 0 50n','.tran 10n .9m 0 10n')
 name='vin'+str(vin).replace('.','p')+'-'+mode+('-tight' if tight else '')
 deck=OUT/(name+'.cir');deck.write_text(s)
 rows.append({'name':name,'vin_v':vin,'mode':mode,'tight':tight,'deck':str(deck.relative_to(ROOT)),
  'parent_deck':str(parent.relative_to(ROOT)),'changes':['PS_SYNC tied to VSYS instead of0'] if mode=='forced_PWM' else ['reltol, abstol, vntol tightened10x; maximum step50ns to10ns'],
  'native_hardware_changed':False})
report={'design_ready':False,'status':'PAIRED_DIAGNOSTIC_DECKS_CREATED','cases':rows,
 'scope':'Same isolated converter/bounded load/effective capacitor scenario as parent; no battery/BQ24074/USB qualification',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),source/'artifact-manifest.json',*[ROOT/r['parent_deck'] for r in rows]]},
 'artifact_sha256':{r['deck']:sha(ROOT/r['deck']) for r in rows}}
(OUT/'native-input.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(rows,indent=2))
