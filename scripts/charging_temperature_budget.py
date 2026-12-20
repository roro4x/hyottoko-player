"""Explore charger trip windows from manufacturer data; not a safety release.
Nominal Semitec R/T is log-interpolated. R25/B corner envelopes are a model,
not guaranteed total curve accuracy; electrical response and coupling untested.
"""
from pathlib import Path
from itertools import product
import math,json,hashlib
r=Path(__file__).resolve().parents[1]
table=[(-20,71020),(-10,43670),(0,27700),(10,18070),(20,12110),(25,10000),(30,8301),(40,5811),(50,4147),(60,3011),(70,2224)]
def ntc(t,rtol=0,btol=0):
 for (a,ra),(b,rb) in zip(table,table[1:]):
  if a<=t<=b:
   nominal=math.exp(math.log(ra)+(t-a)/(b-a)*math.log(rb/ra))
   return nominal*(1+rtol)*math.exp(3435*btol*(1/(t+273.15)-1/298.15))
 raise ValueError(t)
def root(fn,target):
 lo,hi=-20.,70.
 for _ in range(60):
  mid=(lo+hi)/2
  if fn(mid)>target:lo=mid
  else:hi=mid
 return (lo+hi)/2
legacy={}
for name,thresholds in [('cold',[2.0,2.1,2.2]),('hot',[.270,.300,.330])]:
 corners=[]
 for v,i,rt,bt in product(thresholds,[72e-6,75e-6,78e-6],[-.01,.01],[-.01,.01]):
  corners.append(root(lambda t:i*ntc(t,rt,bt),v))
 legacy[name]={'model_min_c':min(corners),'model_max_c':max(corners),
  'nominal_c':root(lambda t:75e-6*ntc(t),2.1 if name=='cold' else .3)}
# Proposed separate hardware window, leaving BQ24074 power path unchanged.
# VBUS -> 3.3k -> LM4040AIM3-2.5 shunt. Reference -> 10k -> NTC.
# Sensor node -> divider 130k/100k -> INA, 294k/100k -> INB.
# TLV6710 output AND -> TPS3808 MR/reference check -> Schmitt buffer ->
# open-drain inverter -> charge disable. Integrated in Rev C; physical qualification remains open.
def voltages(t,values,rt,bt,ia,ib):
 rb,ah,al,bh,bl,vref=values
 # Solve loaded node, including signed input currents through both dividers.
 gn=1/ntc(t,rt,bt)
 vn=(vref/rb-ia*al/(ah+al)-ib*bl/(bh+bl))/(1/rb+gn+1/(ah+al)+1/(bh+bl))
 return vn*al/(ah+al)-ia*ah*al/(ah+al),vn*bl/(bh+bl)-ib*bh*bl/(bh+bl)
nom=[10000,130000,100000,294000,100000,2.5]
def window_corners(resistor_tolerance):
 proposed={}
 for name,col,thresholds,nominal_threshold in [('cold',1,[.397,.403],.4),('hot',0,[.397,.403],.4),
  ('cold_resume',1,[.387,.400],.3945),('hot_resume',0,[.400,.413],.4055)]:
  extrema=[float('inf'),float('-inf')]
  for bits in product([-1,1],repeat=6):
   values=[v*(1+sign*(resistor_tolerance if i<5 else .01)) for i,(v,sign) in enumerate(zip(nom,bits))]
   # 25nA worst input current bound; +/-1% reference includes A-grade
   # 19mV temperature limit plus <=1mV current regulation in this scenario.
   for rt,bt,ia,ib,threshold in product([-.01,.01],[-.01,.01],[-25e-9,25e-9],[-25e-9,25e-9],thresholds):
    t=root(lambda t:voltages(t,values,rt,bt,ia,ib)[col],threshold)
    extrema=[min(extrema[0],t),max(extrema[1],t)]
  proposed[name]={'model_min_c':extrema[0],'model_max_c':extrema[1],
   'nominal_trip_c':root(lambda t:voltages(t,nom,0,0,0,0)[col],nominal_threshold)}
 return proposed

proposed=window_corners(.01)
# Independent drift signs bound each resistor over -40..85C relative to 25C.
# Initial 1% and 100ppm/C drift are multiplied; aging/assembly not included.
resistor_tolerance=(1+.01)*(1+65*100e-6)-1
with_tcr=window_corners(resistor_tolerance)
# Reference current at minimum USB voltage and maximum shorted-probe load.
vref_hi=2.5*1.01
ref_supply_min=(4.35-vref_hi)/(3300*1.01)
probe_load_max=vref_hi/(10000*.99)
tcr_ref_supply_min=(4.35-vref_hi)/(3300*(1+resistor_tolerance))
tcr_probe_load_max=vref_hi/(10000*(1-resistor_tolerance))
tcr_logic_ref_min=tcr_ref_supply_min-tcr_probe_load_max-20e-6-2.525/(47000*(1-resistor_tolerance))-1.7e-6-5e-6
tcr_ref_upper=(5.5-2.475)/(3300*(1-resistor_tolerance))
assert tcr_logic_ref_min>65e-6 and tcr_ref_upper<1e-3
report={'design_ready':False,'legacy_bq24074_with_103jt':legacy,
 'legacy_meets_battery_0_to_45_c':False,'proposed_external_window':proposed,
 'selected_resistor_tcr_scenario':{'electronics_temperature_c':[-40,85],'reference_temperature_c':25,'tcr_ppm_per_c':100,'resistor_total_bound_fraction':resistor_tolerance,'window':with_tcr,'reference_min_loaded_a':tcr_logic_ref_min,'reference_max_a':tcr_ref_upper,'scope':'Initial tolerance plus TCR only; not aging, soldering, full NTC curve error or thermal coupling'},
 'reference_current_min_with_shorted_probe_a':ref_supply_min-probe_load_max,
 'reference_current_min_guard_logic_loaded_a':ref_supply_min-probe_load_max-20e-6-2.525/(47000*.99)-1.7e-6-5e-6,
 'lm4040_required_min_current_a':65e-6,
 'reference_current_upper_bound_a':(5.5-2.475)/(3300*.99),
 'proposed_nominal_components':{'ntc':'Semitec 103JT-025','comparator':'TLV6710DDCR',
 'shunt':'LM4040AIM3-2.5/NOPB','sensor_pullup_ohm':10000,'reference_feed_ohm':3300,
 'hot_divider_ohm':[130000,100000],'cold_divider_ohm':[294000,100000]},
 'sources':{'bq24074':'https://www.ti.com/lit/ds/symlink/bq24074.pdf',
 'ntc':'https://static.chipdip.ru/lib/836/DOC028836559.pdf',
 'comparator':'https://www.ti.com/lit/ds/symlink/tlv6710.pdf','shunt':'https://www.ti.com/lit/ds/symlink/lm4040-n.pdf'},
 'limits':['Exploratory static model; integrated in Rev C but no charge qualification release',
 'R/T interpolation and B25/85 tolerance do not guarantee the complete thermistor error envelope',
 'Independent entry/resume corner envelopes; not joint probability or device transient behaviour',
 'Exact guard semiconductor and resistor offers documented; startup/brownout, component fault coverage and thermal coupling open',
 'Input current bounds conservatively applied to proposed sub-1V comparator inputs',
 'No pressure on sensor; film mounting and battery tolerance/swelling requirements still open',
 'Thermistor aging, self-heating, gradients and thermal lag are not included'],
 'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
assert ref_supply_min-probe_load_max-20e-6-2.525/(47000*.99)-1.7e-6-5e-6>65e-6
assert (5.5-2.475)/(3300*.99)<1e-3
assert proposed['cold']['model_min_c']>0 and proposed['hot']['model_max_c']<45
assert with_tcr['cold']['model_min_c']>0 and with_tcr['hot']['model_max_c']<45
out=r/'hardware/reports/charging-temperature-budget.json';out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
