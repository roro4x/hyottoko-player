"""Compare modes and solver settings without promoting a numerical result to hardware proof."""
from pathlib import Path
import json,hashlib,gzip,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/power-mode-diagnostic';PARENT=ROOT/'simulation/power-load-step'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads((OUT/'native-input.json').read_text())
for rel,h in {**n['source_sha256'],**n['artifact_sha256']}.items():assert sha(ROOT/rel)==h,rel
sources=[Path(__file__),OUT/'native-input.json',ROOT/'scripts/run_ngspice_shared.py'];rows=[]
fig,axes=plt.subplots(3,2,figsize=(12,8.5),layout='constrained')
def load(p):
 a=np.loadtxt(p,skiprows=1);assert np.isfinite(a).all() and np.all(np.diff(a[:,0])>=0) and abs(a[-1,0]-.0009)<1e-12
 return a
def metrics(a):
 t=a[:,0];v=a[:,2];i=a[:,3];ib=-a[:,4];result={}
 for label,lo,hi in [('pre',.00045,.00049),('rise',.0005,.00055),('high',.00055,.00069),('fall',.0007,.00075),('post',.00085,.0009)]:
  ix=(t>=lo)&(t<=hi);tt=t[ix];duration=tt[-1]-tt[0];mean=lambda y:float(np.trapezoid(y[ix],tt)/duration)
  result[label]={'interval_s':[lo,hi],'VOUT_min_v':float(v[ix].min()),'VOUT_max_v':float(v[ix].max()),'VOUT_mean_v':mean(v),
   'IL_min_a':float(i[ix].min()),'IL_max_a':float(i[ix].max()),'IL_rms_a':mean(i*i)**.5,
   'negative_IL_below_minus10mA_time_fraction':mean((i<-.01).astype(float)),
   'source_mean_current_a':mean(ib),'source_peak_current_a':float(ib[ix].max())}
 return result
def plot(ax,a,col,label,color):
 t=a[:,0]*1000;y=a[:,col];step=max(1,len(y)//1800);count=len(y)//step;b=y[:count*step].reshape(count,step);start=np.arange(count)*step
 ix=np.unique(np.r_[start+b.argmin(axis=1),start+b.argmax(axis=1),len(y)-1]);ax.plot(t[ix],y[ix],lw=.7,label=label,color=color)
for c in n['cases']:
 ep=OUT/(c['name']+'.execution.json');e=json.loads(ep.read_text());assert not e['error_messages'] and not e['controlled_exit_events']
 assert all(v==0 for v in e['command_status'].values()) and e['deck_sha256']==sha(ROOT/c['deck'])
 raw=OUT/(c['name']+'.dat');packed=OUT/(c['name']+'.dat.gz')
 if raw.exists():
  assert sha(raw)==e['output_sha256']
  with raw.open('rb') as f,gzip.open(packed,'wb',compresslevel=6) as dest:shutil.copyfileobj(f,dest)
  with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
  raw.unlink()
 with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
 a=load(packed);assert a.shape[1]==8
 basepath=PARENT/('vin'+str(c['vin_v']).replace('.','p')+'-effective-bounded.dat.gz');base=load(basepath)
 m,bm=metrics(a),metrics(base);negative=a[:,3]<-.01;settled=a[:,0]>=.00045
 t=a[settled,0];duration=t[-1]-t[0]
 gate_stats={}
 for name,condition in [('PSOFF_N_high',a[:,5]>.5),('PSOFF_N_low',a[:,5]<=.5),('BUCKDRV_high',a[:,6]>.5),('BOOSTDRV_high',a[:,7]>.5)]:
  gate_stats[name]={'time_fraction':float(np.trapezoid(condition[settled].astype(float),t)/duration),
    'negative_IL_joint_time_fraction':float(np.trapezoid((condition&negative)[settled].astype(float),t)/duration)}
 row={**c,'samples':len(a),'windows':m,'parent_windows':bm,'internal_logic_diagnostics_after450us':gate_stats,
   'all_checked_window_VOUT_within3p0_3p6':all(w['VOUT_min_v']>=3 and w['VOUT_max_v']<=3.6 for w in m.values()),
   'whole_IL_minmax_a':[float(a[:,3].min()),float(a[:,3].max())],
   'window_differences':{k:{field:m[k][field]-bm[k][field] for field in ['VOUT_min_v','VOUT_max_v','VOUT_mean_v','IL_min_a','IL_max_a','IL_rms_a','source_mean_current_a']} for k in m}}
 rows.append(row);sources.extend([ep,packed,basepath])
 if not c['tight']:
  col=0 if c['vin_v']==3 else 1
  for idx,field,label in [(0,2,'VOUT, В'),(1,3,'IL, А'),(2,4,'I(V_BAT), А')]:
   ax=axes[idx,col];plot(ax,base,field,'PS/SYNC=GND','#9ca3af');plot(ax,a,field,'PS/SYNC=VIN','#0f766e');ax.grid(alpha=.15);ax.set(xlabel='Время, мс',ylabel=label)
  axes[0,col].set_title(f'Вход {c["vin_v"]} В');axes[0,col].legend(fontsize=8)
fig.suptitle('Сравнение режимов TPS63031; нагрузка0,2 → 0,5 → 0,2 А\nТиповая модель; полная силовая цепь и аппаратная применимость не квалифицированы',fontsize=12)
for ext in ['png','svg']:fig.savefig(OUT/('mode-comparison.'+ext),dpi=160)
r={'status':'PAIRED_MODE_AND_TOLERANCE_DIAGNOSTIC_REVIEW_REQUIRED','design_ready':False,'native_hardware_changed':False,
 'cases':rows,'limits':['Paired isolated model diagnostic; actual chip efficiency/current limits, full battery/USB/charger and RF not proven',
 'Tighter run changes timestep and tolerances jointly; phase-sensitive extrema are not pointwise waveform convergence',
 'Internal gate statistics describe this macro-model only; correlation is not a verified defect mechanism'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources}}
(OUT/'mode-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'cases':[{k:c[k] for k in ['name','whole_IL_minmax_a','all_checked_window_VOUT_within3p0_3p6','windows']} for c in rows]},indent=2))
