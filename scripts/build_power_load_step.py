"""Native-netlist-derived isolated converter stress scenarios, not a whole supply."""
from pathlib import Path
import hashlib,json,csv
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/power-load-step';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
net=ROOT/'hardware/alps-rc-study/schematic/reports/hyottoko-bt-rev-c.net'
if not net.exists():
 candidates=list((ROOT/'hardware/alps-rc-study').rglob('*.net'))
 assert len(candidates)==1,candidates
 net=candidates[0]
t=loads(net.read_text());comps={child(c,'ref')[1]:c for c in children(child(t,'components'),'comp')};pins={}
for row in children(child(t,'nets'),'net'):
 for p in children(row,'node'):pins[child(p,'ref')[1],child(p,'pin')[1]]=child(row,'name')[1]
bom={r['Reference']:r for r in csv.DictReader((ROOT/'hardware/alps-rc-study/schematic/bom-draft.csv').open())}
assert bom['U3']['MPN']=='TPS63031DSKR' and bom['L1']['MPN']=='LPS3015-152MRC'
assert [pins['U3',str(i)] for i in [1,2,3,4,5,6,7,8,9,10,11]]==['+3V3','SW_L2','GND','SW_L1','VSYS','REG_EN','GND','REG_VINA','GND','+3V3','GND']
groups={'input':['C3','C4','C19'],'output':['C6','C7','C8','C11']}
for group,refs in groups.items():
 for ref in refs:
  assert bom[ref]['MPN']=='GRM21BR61A106KE19L'
  assert pins[ref,'1']==('VSYS' if group=='input' else '+3V3') and pins[ref,'2']=='GND'
cap=json.loads((ROOT/'hardware/rev-c/reports/power-capacitance-budget.json').read_text())
in_factor=cap['scenarios'][1]['model_uf']/20;out_factor=cap['scenarios'][3]['model_uf']/20
lib=ROOT/'simulation/vendor/tps63031/original/SLVMBA5/TPS63031_TRANS.LIB'
cases=[]
for vin,bounded in [(3.,False),(4.2,False),(3.,True),(4.2,True)]:
 name='vin'+str(vin).replace('.','p')+'-effective'+('-bounded' if bounded else '')
 ci=30*in_factor;co=40*out_factor
 deck=OUT/(name+'.cir')
 load=('V_LOAD LOAD_COMMAND 0 PWL(0 .2 500u .2 501u .5 700u .5 701u .2)\n'
       'B_LOAD OUT 0 I={V(LOAD_COMMAND)*LIMIT(V(OUT)/.5,0,1)}' if bounded else
       'I_LOAD OUT 0 PWL(0 .2 500u .2 501u .5 700u .5 701u .2)')
 deck.write_text(f'''Isolated TPS63031 load step; scenario only
.include "{lib}"
V_BAT BAT 0 {vin}
R_SOURCE BAT VSYS .25
C_IN VSYS 0 {ci}u
V_ENABLE EN 0 PWL(0 0 50u 0 51u 3.3)
R_VINA VSYS VINA .05
C_VINA VINA 0 100n
L_POWER L1 IND_DCR 1.5u IC=0
R_DCR IND_DCR L2 .1
C_OUT OUT 0 {co}u
{load}
X_U3 EN OUT L1 L2 0 VSYS OUT 0 VINA 0 0 TPS63031_TRANS
.options method=gear maxord=2 reltol=.002 abstol=1n vntol=1u
.tran 50n .9m 0 50n
.end
''')
 cases.append({'name':name,'deck':str(deck.relative_to(ROOT)),'battery_terminal_v_scenario':vin,'load_has_low_voltage_rolloff':bounded,
  'downstream_source_R_ohm_scenario':.25,'l_uH':1.5,'dcr_ohm_at25C':.1,
  'input_effective_uF_scenario':ci,'output_effective_uF_scenario':co,'stop_s':.0009})
r={'design_ready':False,'status':'DECKS_DERIVED_FROM_CURRENT_ELECTRICAL_VARIANT','cases':cases,'native_netlist':str(net.relative_to(ROOT)),
 'capacitor_groups':groups,'PS_SYNC':'GND as native PCB/schematic',
 'scope':['Isolated TPS63031, ideal battery terminal and enable; no BQ24074, PCM, USB or battery chemistry',
 '0.2 to0.5A output load is a source-capability scenario, not measured player demand or SD worst case',
 'Remote and local capacitors lumped; ESR/ESL and trace dynamics omitted; effective factors inherited assumptions, not guaranteed bounds',
 'Unmodified TI typical PSpice model; prior reverse-current applicability question remains open'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),net,ROOT/'hardware/alps-rc-study/schematic/bom-draft.csv',ROOT/'hardware/rev-c/reports/power-capacitance-budget.json',lib]},
 'artifact_sha256':{str((ROOT/c['deck']).relative_to(ROOT)):sha(ROOT/c['deck']) for c in cases}}
(OUT/'native-input.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
