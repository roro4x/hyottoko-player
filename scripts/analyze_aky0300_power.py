"""Auditable power feasibility bounds, not a switching/SoC simulation."""
from pathlib import Path
import hashlib,json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/battery-aky0300';OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
# Terminal voltage at pack leads: internal cell/PCM droop is already reflected
# in this boundary voltage. Additional R is downstream only, not cell ESR.
LIMIT=.320;VOUT=3.3;IQ=.001
voltages=[3.,3.3,3.7,4.2];efficiencies=[.75,.85,.95,1.]
resistances=[0.,.25,.5];loads=[.10,.15,.20,.25,.32,.5,.6]
def demand(v,eta,r,load,iq=IQ):
 # (I-iq)*(v-I*r)=Pout/eta; stable smaller root. Stable formula avoids cancellation.
 p=VOUT*load/eta
 if r==0:return iq+p/v
 a=v+r*iq;disc=a*a-4*r*(v*iq+p)
 if disc<0:return None
 return 2*(v*iq+p)/(a+math.sqrt(disc))
def capacity(v,eta,r,iq=IQ):return eta*(v-LIMIT*r)*(LIMIT-iq)/VOUT
rows=[];max_residual=0.
for v in voltages:
 for eta in efficiencies:
  for r in resistances:
   for load in loads:
    i=demand(v,eta,r,load)
    if i is not None:max_residual=max(max_residual,abs((i-IQ)*(v-i*r)-VOUT*load/eta))
    rows.append({'pack_terminal_v':v,'converter_efficiency_assumed':eta,'downstream_r_ohm_assumed':r,
     'output_load_a_scenario':load,'input_iq_a_assumed':IQ,'pack_current_a':i,
     'within_cell_320mA_limit':i is not None and i<LIMIT})
assert max_residual<1e-12
# Boundary formula verified by substituting back into the independent quadratic.
for v in voltages:
 for eta in efficiencies:
  for r in resistances:assert abs(demand(v,eta,r,capacity(v,eta,r))-LIMIT)<1e-12
charger=json.loads((ROOT/'hardware/rev-c/reports/charger-current-budget.json').read_text())
lo,hi=charger['programmed_charge_factor_scenario_a']
assert hi<LIMIT
# Operating max and reference test currents are separate facts, no automatic
# equality requirement64mA is imposed. Pack qualification remains incomplete.
needed_r=890/.064
candidate_ri=5490.;tol=.0201
candidate_range=[.9*300/(candidate_ri*(1+tol)),1.1*300/(candidate_ri*(1-tol))]
assert candidate_range[1]<.064
cap=json.loads((ROOT/'hardware/rev-c/reports/power-capacitance-budget.json').read_text())
cuf=next(x['model_uf'] for x in cap['scenarios'] if x['name']=='converter_output_local')
hold=[]
for c in [cuf,20.,47.,100.]:
 # Optimistic ideal output energy store; real falling-load power scales with V.
 # Use a constant1.65W stress load and the BAT limit's maximum3.3V output power.
 p_load=VOUT*.5;p_supply=VOUT*capacity(3.,.85,.25)
 energy=.5*c*1e-6*(3.3**2-3.0**2)
 hold.append({'effective_output_cap_uf_scenario':c,'constant_load_w_scenario':p_load,
  'available_continuous_output_w_scenario':p_supply,'energy_3p3_to3p0_j':energy,
  'ideal_energy_hold_us':1e6*energy/(p_load-p_supply)})
# Energy estimate cannot establish ESR, feedback, battery limit, or a safe pulse.
runtime=[]
for current in [.06,.08,.10,.15,.20]:
 runtime.append({'average_battery_current_a_assumed':current,'usable_capacity_fraction_assumed':.8,
                 'hours':.320*.8/current})
fig,axes=plt.subplots(1,2,figsize=(12,5.4),layout='constrained')
xs=np.linspace(3,4.2,150)
for eta in [.75,.85,.95]:axes[0].plot(xs,[1000*capacity(v,eta,.25) for v in xs],label=f'Assumed efficiency {eta:.0%}')
axes[0].axhline(500,color='#a83832',ls='--',label='ESP32 source capability recommendation')
axes[0].set(xlabel='Pack terminal voltage (V)',ylabel='Available 3.3V output current (mA)',
 title='320mA battery limit; assumed R=0.25 ohm, IQ=1mA',ylim=(0,560))
axes[0].legend(fontsize=8);axes[0].grid(alpha=.2)
for v in [3.,3.7,4.2]:
 ys=[1000*demand(v,.85,.25,load) for load in np.linspace(.05,.6,150)]
 axes[1].plot(np.linspace(50,600,150),ys,label=f'Pack terminal {v:.1f}V')
axes[1].axhline(320,color='#a83832',ls='--',label='Cell maximum 320mA')
axes[1].set(xlabel='3.3V load scenario (mA)',ylabel='Battery current (mA)',title='Assumed 85% conversion, downstream R=0.25 ohm')
axes[1].legend(fontsize=8);axes[1].grid(alpha=.2)
fig.suptitle('AKY0300 power feasibility — analytical scenarios, NOT device qualification',fontsize=13)
for ext in ['png','svg']:fig.savefig(OUT/('power-envelope.'+ext),dpi=160)
report={'status':'AKY0300_CANNOT_COVER_FULL_500MA_SOURCE_CAPABILITY','design_ready':False,
 'battery_selected':False,'pcb_modified':False,'switching_simulation':False,'actual_bt_consumption_bound_known':False,
 'battery_cell_discharge_limit_a':LIMIT,'pack_pcm_trip_and_pulse_ratings_known':False,
 'esp32_recommended_3p3v_source_capability_a':.5,'recommendation_is_measured_load':False,
 'ideal_min_battery_current_for_500ma_at4p2v_a':3.3*.5/4.2,
 'source_capability_at_low_battery_scenario_a':capacity(3.,.85,.25),
 'battery_needed_for_500ma_at3v_eta85_r0p25_iq1ma_a':demand(3.,.85,.25,.5),
 'analytic_max_power_residual_w':max_residual,'scenario_rows':rows,
 'current_charger':{'nominal_a':charger['nominal_programmed_charge_a'],'factor_scenario_a':[lo,hi],
  'reference_standard_current_a':.064,'cell_max_a':.320,'within_cell_max_in_factor_scenario':hi<LIMIT,
  'r_for_nominal64ma_ohm':needed_r,'bq24074_recommended_r_max_ohm':8900,
  'charge_current_alone_requires_replacement':False,
  'temperature_intermediate_rate_handling':'Operating cell table permits0..45C; quick test method states10..45C. Protocol interpretation is distinct from current limit. Conservative10..45C envelope would need a colder trip revision; existing model lower limit~3.96C does not cover it.',
  'other_unclosed_items':['CV tolerance and conflicting wording4.2V nominal/4.30V upper onp7',
   'PCM current/thresholds/delay absent','thermal placement and full startup/fault qualification','USB input available current and charging timer at playback']},
 'bq25185_candidate_only':{'source_revision':'SLUSF65B August2026','source_pdf':'docs/datasheets/bq25185.pdf',
  'charge_range_a':[.005,1.],'candidate_r_iset_ohm':candidate_ri,'nominal_a':300/candidate_ri,
  'using_charge_accuracy_plus_minus10pct_and_resistor_bound':tol,'current_scenario_a':candidate_range,
  'kiset_plus_minus5pct_not_double_counted':True,
  'vset_4p1_uses_500ma_or1100ma_input_only':True,'vset_4p2_has_100ma_option':True,
  'vset_4p2_plus_minus0p5pct_v':[4.2*.995,4.2*1.005],
  'vset_4p1_plus_minus0p5pct_v':[4.1*.995,4.1*1.005],
  'qualified_retail_rf_offer_found':False,'selected':False,
  'replacement_decision':'Not adopted: exact64mA test protocol is not an operating current maximum, replacement does not solve discharge capability; current50mA-boundary stability and all pin/TS/powerpath/retail qualifications would need separate design'},
 'capacitor_energy_scenarios':hold,'capacitor_model_effective_uf':cuf,'effective_cap_is_guaranteed':False,
 'runtime_scenarios_not_prediction':runtime,
 'required_next_step':'Find documented thin RF-retail pack with approximately0.7A-or-more discharge capability, or validate a justified lower system load envelope including SD and CPU; do not accept130mA typical chip RF current as a maximum',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'docs/datasheets/akyga-aky0300.pdf',
  ROOT/'docs/datasheets/bq24074.pdf',ROOT/'docs/datasheets/esp32-mini-1.pdf',ROOT/'docs/datasheets/bq25185.pdf',
  ROOT/'hardware/rev-c/reports/charger-current-budget.json',ROOT/'hardware/rev-c/reports/power-capacitance-budget.json',
  ROOT/'hardware/reports/charging-temperature-budget.json']}}
(OUT/'power-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','ideal_min_battery_current_for_500ma_at4p2v_a','source_capability_at_low_battery_scenario_a','battery_needed_for_500ma_at3v_eta85_r0p25_iq1ma_a','capacitor_energy_scenarios']},indent=2))
