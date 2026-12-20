"""Inspect complete ngspice traces and plot the first limited-scope studies.
Run using .venv-simulation; source traces are never replaced with fitted curves.
"""
from pathlib import Path
import json,hashlib,gzip,os
os.environ.setdefault('MPLCONFIGDIR','/tmp/hyottoko-matplotlib')
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'simulation/reports'
def trace(name):
 p=out/(name+'.dat')
 if not p.exists():p=Path(str(p)+'.gz')
 x=np.loadtxt(p,skiprows=1)
 # Default wrdata precision can print adjacent adaptive time points identically.
 # Keep both samples for extrema; zero-width intervals contribute no integral.
 assert np.isfinite(x).all() and np.all(np.diff(x[:,0])>=0) and x[-1,0]>x[0,0]
 return p,x

front_path,f=trace('rev-c-guard-frontend')
meta_path=ROOT/'simulation/decks/rev-c-guard-frontend.json'
meta=json.loads(meta_path.read_text());checks=[]
for case in meta['cases']:
 a=case['start_s']+80e-6;b=case['stop_s']-20e-6
 rows=f[(f[:,0]>=a)&(f[:,0]<=b)]
 assert len(rows)>10
 ok=np.all(rows[:,4]>4.5) if case['expected_window_ok'] else np.all(rows[:,4]<.1)
 assert ok,case['name']
 checks.append(dict(case,settled_min_v=float(rows[:,4].min()),settled_max_v=float(rows[:,4].max()),samples=len(rows),status='PASS'))
transients=[]
for a,b in [(400e-6,600e-6),(800e-6,1000e-6)]:
 rows=f[(f[:,0]>=a)&(f[:,0]<b)];peak=int(rows[:,4].argmax())
 transients.append({'interval_s':[a,b],'peak_v':float(rows[peak,4]),'peak_time_s':float(rows[peak,0]),
                    'time_above_mr_guaranteed_low_s':float(np.trapezoid((rows[:,4]>1.5).astype(float),rows[:,0]))})
front_report={'status':'SETTLED_PASS_TRANSIENT_REVIEW','cases':checks,'data_points':len(f),'last_time_s':float(f[-1,0]),
 'fault_to_fault_transients':transients,
 'mr_note':'At 5V TPS3808 guarantees LOW to 1.5V and HIGH from 3.5V. A pulse into the undefined region requires full supervisor/CE simulation, not a high-level assertion.',
 'scope':meta['scope'],'hardware_tested':False,'design_ready':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),front_path,meta_path]}}
(out/'rev-c-guard-frontend-check.json').write_text(json.dumps(front_report,indent=2)+'\n')

power_path,p=trace('tps63031-first-transient');t=p[:,0];v=p[:,3];current=p[:,4]
assert len(p)>10000 and abs(t[-1]-.002)<1e-10
steady=t>=.001
v_min=float(v[steady].min());v_max=float(v[steady].max())
within=(v>=3.3*.95)&(v<=3.3*1.05)
bad=np.flatnonzero(~within);settled=float(t[bad[-1]+1]) if len(bad) and bad[-1]+1<len(t) else None
report={'status':'REVIEW_REQUIRED','solver_completed':True,'data_points':len(p),'last_time_s':float(t[-1]),
 'nominal_startup_voltage_band_pass':bool(np.all(within[steady])),
 'steady_interval_s':[.001,.002],'steady_vout_min_v':v_min,'steady_vout_max_v':v_max,
 'steady_ripple_peak_to_peak_v':v_max-v_min,
 'steady_time_weighted_mean_v':float(np.trapezoid(v[steady],t[steady])/(t[steady][-1]-t[steady][0])),
 'last_exit_from_five_percent_band_s':settled,
 'inductor_current_min_a':float(current.min()),'inductor_current_max_a':float(current.max()),
 'nominal_conditions':{'input_v':3.7,'source_resistance_ohm':.05,'load_resistance_ohm':16.5,
                       'l_h':1.5e-6,'dcr_ohm':.1,'input_cap_f':30e-6,'output_cap_f':40e-6},
 'scope':'First isolated regulator study using unmodified TI TPS63031 transient model; lumped nominal capacitors, ideal enable source and fixed resistor load',
 'review_items':['Substantial negative inductor current observed: investigate model/mode compatibility before efficiency or loss claims',
                 'No source/BQ24074/USB100 interaction, load burst, depleted battery, effective-capacitance/ESR/ESL corners, thermal or PCB simulation',
                 'Ideal enable voltage replaces actual switch/R30/R6; all nominal bulk is lumped without PCB impedance',
                 'TI model is 2015 PSpice typical model, not a guarantee of hardware behaviour or all current-limit corners'],
 'hardware_tested':False,'design_ready':False,
 'source_sha256':{str(q.relative_to(ROOT)):hashlib.sha256(q.read_bytes()).hexdigest() for q in [Path(__file__),power_path,ROOT/'simulation/decks/tps63031-first-transient.cir',ROOT/'simulation/vendor/tps63031/original/SLVMBA5/TPS63031_TRANS.LIB']}}
assert report['nominal_startup_voltage_band_pass']
(out/'tps63031-first-check.json').write_text(json.dumps(report,indent=2)+'\n')

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.grid':True,'grid.alpha':.20})
fig,axs=plt.subplots(2,1,figsize=(10,6),sharex=True,layout='constrained')
axs[0].plot(f[:,0]*1e3,f[:,2],label='TEMP_HOT')
axs[0].plot(f[:,0]*1e3,f[:,3],label='TEMP_COLD')
axs[0].axhline(.4,color='gray',ls='--',label='0,4 В')
axs[0].set_ylabel('Входы, В');axs[0].legend(ncol=3,loc='upper right')
axs[1].plot(f[:,0]*1e3,f[:,4],color='#196B43')
axs[1].set_ylabel('TEMP_WINDOW_OK, В');axs[1].set_xlabel('Время, мс')
for c in meta['cases']:
 axs[1].axvline(c['start_s']*1e3,color='gray',alpha=.2)
 axs[1].text((c['start_s']+100e-6)*1e3,5.3,c['name'],ha='center',fontsize=7)
axs[1].set_ylim(-.3,5.9)
fig.suptitle('Rev C: вход температурного контроля — модель TI TLV6710\nИдеальные 5 В / 2,5 В; супервизор и CE не включены')
fig.savefig(out/'guard-frontend.png',dpi=160);fig.savefig(out/'guard-frontend.svg');plt.close(fig)

def extrema_indices(y,bins=2500):
 step=max(1,len(y)//bins);count=len(y)//step
 grid=y[:count*step].reshape(count,step);base=np.arange(count)*step
 return np.unique(np.r_[base+grid.argmin(axis=1),base+grid.argmax(axis=1),len(y)-1])
fig,axs=plt.subplots(3,1,figsize=(10,8),layout='constrained')
i=extrema_indices(v);axs[0].plot(t[i]*1e3,v[i],lw=.8)
axs[0].axhspan(3.135,3.465,color='#196B43',alpha=.1,label='3,3 В ±5%')
axs[0].set_ylabel('Выход, В');axs[0].set_xlabel('Время, мс');axs[0].legend()
zoom=t>=.00198
axs[1].plot(t[zoom]*1e6,v[zoom],lw=.7);axs[1].set_ylabel('Выход, В');axs[1].set_xlabel('Время, мкс — последние 20 мкс')
axs[2].plot(t[zoom]*1e6,current[zoom],lw=.7,color='#9B3929');axs[2].axhline(0,color='gray',ls='--')
axs[2].set_ylabel('Ток дросселя, А');axs[2].set_xlabel('Время, мкс')
fig.suptitle('TPS63031: первый расчёт пуска — модель TI\n3,7 В; нагрузка 16,5 Ом; номинальные сосредоточенные C; требуется дальнейший разбор')
fig.savefig(out/'tps63031-first.png',dpi=160);plt.close(fig)
print(json.dumps({'guard_cases':len(checks),'guard_status':front_report['status'],'regulator_status':report['status'],
                  'vout_range_v':[v_min,v_max],'coil_current_range_a':[report['inductor_current_min_a'],report['inductor_current_max_a']]},indent=2))
