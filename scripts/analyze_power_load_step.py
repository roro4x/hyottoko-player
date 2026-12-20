"""Inspect complete isolated switching traces; retain adverse results explicitly."""
from pathlib import Path
import hashlib,json,gzip,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/power-load-step'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads((OUT/'native-input.json').read_text())
for rel,h in {**n['source_sha256'],**n['artifact_sha256']}.items():assert sha(ROOT/rel)==h,rel
reports=[];sources=[Path(__file__),ROOT/'scripts/run_ngspice_shared.py',OUT/'native-input.json']
figures={key:plt.subplots(3,2,figsize=(12,9),layout='constrained') for key in [False,True]}
def decimate(t,y):
 step=max(1,len(y)//1800);count=len(y)//step;blocks=y[:count*step].reshape(count,step);base=np.arange(count)*step
 ids=np.unique(np.r_[base+blocks.argmin(axis=1),base+blocks.argmax(axis=1),len(y)-1]);return t[ids],y[ids]
for index,c in enumerate(n['cases']):
 column=index%2;fig,axes=figures[c['load_has_low_voltage_rolloff']]
 name=c['name'];ep=OUT/(name+'.execution.json');e=json.loads(ep.read_text());deck=ROOT/c['deck']
 assert not e['error_messages'] and not e['controlled_exit_events'] and all(v==0 for v in e['command_status'].values())
 assert e['deck_sha256']==sha(deck)
 raw=OUT/(name+'.dat');packed=OUT/(name+'.dat.gz')
 if raw.exists():
  assert sha(raw)==e['output_sha256']
  with raw.open('rb') as src,gzip.open(packed,'wb',compresslevel=6) as dest:shutil.copyfileobj(src,dest)
  with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
  raw.unlink()
 with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
 a=np.loadtxt(packed,skiprows=1);assert a.shape[1]==7 and np.isfinite(a).all()
 t=a[:,0];assert np.all(np.diff(t)>=0) and abs(t[-1]-c['stop_s'])<1e-12
 vs,vout,il,ib=a[:,1],a[:,2],a[:,3],-a[:,4]
 def interval(lo,hi):
  # Include only samples inside each advertised window.
  ix=(t>=lo)&(t<=hi);tt=t[ix];assert len(tt)>100
  duration=tt[-1]-tt[0];mean=lambda y:float(np.trapezoid(y[ix],tt)/duration)
  return {'time_s':[lo,hi],'sampled_time_s':[float(tt[0]),float(tt[-1])],
    'vout_min_v':float(vout[ix].min()),'vout_max_v':float(vout[ix].max()),'vout_mean_v':mean(vout),
    'within_ESP32_3p0_3p6V_band':bool(np.all((vout[ix]>=3.)&(vout[ix]<=3.6))),
    'VSYS_min_v':float(vs[ix].min()),'inductor_min_a':float(il[ix].min()),'inductor_max_a':float(il[ix].max()),
    'inductor_rms_a':mean(il**2)**.5,'negative_inductor_time_fraction':mean((il<0).astype(float)),
    'source_mean_current_a':mean(ib),'source_peak_current_a':float(ib[ix].max())}
 windows={key:interval(*span) for key,span in {'pre_step':[.00045,.00049],'rise_transient':[.0005,.00055],
   'high_load':[.00055,.00069],'fall_transient':[.0007,.00075],'recovered':[.00085,.0009]}.items()}
 # Independent integral check of external ideal L plus DCR; this does not validate TI internals.
 vk=a[:,5]-a[:,6]-.1*il
 flux=np.trapezoid(vk,t);target=1.5e-6*(il[-1]-il[0]);residual=float(flux-target)
 rectified_flux=float(np.trapezoid(abs(vk),t))
 rr={'name':name,'status':'TRANSIENT_REVIEW_REQUIRED','samples':len(t),'initial_output_v':float(vout[0]),
   'load_has_low_voltage_rolloff':c['load_has_low_voltage_rolloff'],
   'initial_constant_current_sink_has_unphysical_negative_rail':bool(vout[0]<-.01),
   'windows':windows,'whole_trace_inductor_minmax_a':[float(il.min()),float(il.max())],
   'external_L_DCR_integral_KVL_residual_Vs':residual,
   'external_L_DCR_rectified_flux_Vs':rectified_flux,
   'KVL_residual_relative_rectified_flux':abs(residual)/rectified_flux,
   'external_KVL_numerical_convergence_qualified':False}
 reports.append(rr)
 for row,y,label in [(0,vout,'VOUT, В'),(1,il,'Ток L1, А'),(2,ib,'Ток источника, А')]:
  tx,yy=decimate(t*1000,y);axes[row,column].plot(tx,yy,lw=.7)
  axes[row,column].set(xlabel='Время, мс',ylabel=label);axes[row,column].grid(alpha=.15)
  axes[row,column].axvspan(.5,.7,color='#be185d',alpha=.08)
 axes[0,column].set_title(f'Вход {c["battery_terminal_v_scenario"]} В; C уменьшены по сценарию')
 axes[0,column].axhline(3.,color='#be185d',ls='--',lw=.7);axes[0,column].axhline(3.6,color='#be185d',ls='--',lw=.7)
 axes[1,column].axhline(0,color='#6b7280',lw=.6)
 sources.extend([ep,deck,packed])
for bounded,(fig,axes) in figures.items():
 label='Нагрузка спадает ниже0,5 В' if bounded else 'Диагностика: идеальный сток при нулевом питании'
 fig.suptitle('TPS63031: 0,2 → 0,5 → 0,2 А; Rист=0,25 Ом\n'+label+'; типовая модель, квалификация не завершена',fontsize=12)
 for ext in ['png','svg']:fig.savefig(OUT/(('load-step-bounded' if bounded else 'load-step')+'.'+ext),dpi=160)
r={'status':'ISOLATED_LOAD_STEP_SCENARIOS_REVIEW_REQUIRED','design_ready':False,'battery_selected':False,'cases':reports,
 'limits':n['scope']+['Pre-enable ideal constant-current sink may drive rail negative; this study cannot qualify real startup',
 'Energy/KVL check covers only external L/DCR, not the conservation or validity of all internal controlled sources',
 'Sampled extrema and typical-model results do not establish continuous-time device worst cases or efficiency'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources}}
(OUT/'load-step-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'cases':reports},indent=2))
