"""Check exploratory timing/CE traces without promoting a G01 surrogate to G25."""
from pathlib import Path
import json,hashlib,os
os.environ.setdefault('MPLCONFIGDIR','/tmp/hyottoko-matplotlib')
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name,end):
 p=OUT/(name+'.dat');e=OUT/(name+'.execution.json')
 execution=json.loads(e.read_text());deck=Path(execution['deck'])
 assert execution['deck_sha256']==sha(deck)
 assert execution['output_sha256']==sha(p)
 assert all(x==0 for x in execution['command_status'].values())
 assert not execution['error_messages'] and not execution['controlled_exit_events']
 a=np.loadtxt(p,skiprows=1)
 assert len(a)>1000 and np.isfinite(a).all() and np.all(np.diff(a[:,0])>=0)
 assert abs(a[-1,0]-end)<1e-12
 return a,[p,e,deck]
def edges(a,col,level):
 s=a[:,col]>level;i=np.flatnonzero(s[1:]!=s[:-1])+1
 return [{'time_s':float(a[j,0]),'high':bool(s[j])} for j in i]

ref,rpaths=read('tps3808-g01-compatible',.055)
redges=edges(ref,4,2.5)
assert [e['high'] for e in redges]==[True,False,True]
delay=[redges[0]['time_s']-.001001,redges[2]['time_s']-.027001]
assert all(.012<d<.028 for d in delay)
assert np.all(ref[(ref[:,0]>=.0251)&(ref[:,0]<=.0269),4]<.1)
adapt=ROOT/'simulation/models/TPS3808G01_ngspice.json'
model=adapt.with_suffix('.lib');ad=json.loads(adapt.read_text())
assert sha(model)==ad['derived_sha256']
reference={'status':'NOMINAL_G01_TIMING_PASS','design_ready':False,'hardware_tested':False,
 'scope':'Adapted TI G01 model, fixed healthy SENSE, CT open; not fixed-G25 qualification',
 'release_delays_s':delay,'reset_edges_at_half_supply':redges,'points':len(ref),
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),adapt,model,*rpaths]}}
(OUT/'tps3808-g01-timing-check.json').write_text(json.dumps(reference,indent=2)+'\n')

trace,paths=read('rev-c-guard-chain-surrogate',.09)
meta=ROOT/'simulation/decks/rev-c-guard-chain-surrogate.json';md=json.loads(meta.read_text())
for p,want in md['source_sha256'].items():assert sha(ROOT/p)==want,p
checks=[]
for name,start,stop,disabled in [('room',.025,.034,False),('cold',.0351,.0399,True),
 ('hot',.0401,.0449,True),('short',.0451,.0499,True),('open',.0501,.0549,True),
 ('room_recovery',.084,.089,False)]:
 rows=trace[(trace[:,0]>=start)&(trace[:,0]<=stop)]
 assert len(rows)>10
 ok=np.all(rows[:,8]>1.4) if disabled else np.all(rows[:,8]<.4)
 assert ok,name
 checks.append({'name':name,'interval_s':[start,stop],'charge_disabled':disabled,
  'ce_range_v':[float(rows[:,8].min()),float(rows[:,8].max())],'status':'PASS'})
fault=(trace[:,0]>=.0351)&(trace[:,0]<=.0549)
assert np.all(trace[fault,8]>1.4),'Unexpected CE permission during fault-to-fault transitions'
# Most permissive MR interpretation: ALL the undefined region above 0.3VDD
# counts as high. Expand each sampled run by one sample at each end, so the
# interval includes crossing uncertainty. No interpolation of hidden crossings.
subset=trace[fault];high=subset[:,5]>1.5;starts=np.flatnonzero(high&np.r_[True,~high[:-1]])
stops=np.flatnonzero(high&np.r_[~high[1:],True]);runs=[]
for a,b in zip(starts,stops):
 left=max(0,a-1);right=min(len(subset)-1,b+1)
 runs.append({'interval_s':[float(subset[left,0]),float(subset[right,0])],
  'sample_envelope_duration_s':float(subset[right,0]-subset[left,0]),
  'peak_v':float(subset[a:b+1,5].max())})
longest=max((r['sample_envelope_duration_s'] for r in runs),default=0.)
assert longest<.012
ce_edges=edges(trace,8,1.4)
recovery=next(e['time_s'] for e in ce_edges if e['time_s']>.055 and not e['high'])
assert .012<recovery-.055<.028
report={'status':'NOMINAL_SURROGATE_PASS','design_ready':False,'hardware_tested':False,
 'scope':md['scope'],'limitations':md['limitations'],
 'points':len(trace),'last_time_s':float(trace[-1,0]),'settled_cases':checks,
 'ce_edges_at_1p4v':ce_edges,'recovery_to_ce_permission_s':recovery-.055,
 'fault_interval_s':[.0351,.0549],'ce_fault_min_v':float(trace[fault,8].min()),
 'permissive_mr_above_1p5v_runs':runs,'longest_sample_envelope_s':longest,
 'minimum_ct_open_delay_s':.012,
 'release_time_bound_scope':'Sampled-waveform test under healthy 5V, reset already asserted and timer reset by resolved low intervals. Treats all MR undefined region as high. Not proof of G25 startup, glitches between samples or all analog corner behaviour.',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),meta,adapt,*paths]}}
fine,fpaths=read('rev-c-guard-chain-surrogate-fine',.09)
fmeta=ROOT/'simulation/decks/rev-c-guard-chain-surrogate-fine.json'
for p,want in json.loads(fmeta.read_text())['source_sha256'].items():assert sha(ROOT/p)==want,p
for case in checks:
 a,b=case['interval_s'];rows=fine[(fine[:,0]>=a)&(fine[:,0]<=b)]
 assert len(rows)>10
 assert np.all(rows[:,8]>1.4) if case['charge_disabled'] else np.all(rows[:,8]<.4)
ffault=(fine[:,0]>=.0351)&(fine[:,0]<=.0549)
assert np.all(fine[ffault,8]>1.4)
fedges=[e for e in edges(fine,8,1.4) if e['time_s']>.001]
coarse_edges=[e for e in ce_edges if e['time_s']>.001]
assert [e['high'] for e in fedges]==[e['high'] for e in coarse_edges]
deltas=[abs(a['time_s']-b['time_s']) for a,b in zip(fedges,coarse_edges)]
assert len(deltas)==3 and max(deltas)<2e-6
fine_runs=[];q=fine[ffault];h=q[:,5]>1.5
aa=np.flatnonzero(h&np.r_[True,~h[:-1]]);bb=np.flatnonzero(h&np.r_[~h[1:],True])
for a,b in zip(aa,bb):
 fine_runs.append(float(q[min(len(q)-1,b+1),0]-q[max(0,a-1),0]))
assert max(fine_runs,default=0)<.012
report['step_size_comparison']={'status':'CE_BEHAVIOUR_AGREES','max_steps_s':[2e-6,500e-9],
 'fine_points':len(fine),'ce_transition_time_differences_s':deltas,
 'fine_fault_ce_min_v':float(fine[ffault,8].min()),
 'fine_longest_permissive_mr_envelope_s':max(fine_runs,default=0),
 'mr_fault_peak_v_coarse_fine':[float(subset[:,5].max()),float(q[:,5].max())],
 'scope':'Six settled cases and continuous fault CE permission agree. MR pulse peaks differ; no claim of fully converged pulse shape or startup equivalence.'}
report['source_sha256'].update({str(p.relative_to(ROOT)):sha(p) for p in [fmeta,*fpaths]})
(OUT/'rev-c-guard-chain-check.json').write_text(json.dumps(report,indent=2)+'\n')

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.grid':True,'grid.alpha':.2})
fig,axes=plt.subplots(3,1,figsize=(10,8),layout='constrained')
axes[0].plot(trace[:,0]*1e3,trace[:,5],label='MR / TEMP_WINDOW_OK')
axes[0].plot(trace[:,0]*1e3,trace[:,6],label='RESET / TEMP_READY',lw=.8)
axes[0].set_ylabel('Напряжение, В');axes[0].legend(loc='upper right');axes[0].set_xlabel('Время, мс')
axes[1].plot(trace[:,0]*1e3,trace[:,8],color='#196B43',label='CE / CHG_DISABLE')
axes[1].axhline(1.4,color='gray',ls='--',label='CE: гарантированный высокий ≥1,4 В')
axes[1].set_ylabel('CE, В');axes[1].set_xlabel('Время, мс');axes[1].legend(loc='upper right')
for ax in axes[:2]:
 for t in [.035,.04,.045,.05,.055]:ax.axvline(t*1e3,color='gray',alpha=.3)
 ax.axvspan(35,55,color='#9B3929',alpha=.07)
zoom=(trace[:,0]>=.039995)&(trace[:,0]<=.04004)
axes[2].plot((trace[zoom,0]-.04)*1e6,trace[zoom,5],label='MR')
axes[2].plot((trace[zoom,0]-.04)*1e6,trace[zoom,8],label='CE',color='#196B43')
axes[2].axhline(1.5,color='gray',ls='--',label='MR: верх гарантированного LOW')
axes[2].set_xlabel('Время от перехода холод → перегрев, мкс');axes[2].set_ylabel('Напряжение, В');axes[2].legend(loc='upper right')
fig.suptitle('Температурный запрет: исследование цепи до CE\nTI TLV/LVC; G01 вместо G25 в модели; идеальные источники питания')
fig.savefig(OUT/'guard-chain-surrogate.png',dpi=160);fig.savefig(OUT/'guard-chain-surrogate.svg');plt.close(fig)
print(json.dumps({'status':report['status'],'ce_fault_min_v':report['ce_fault_min_v'],
 'recovery_delay_ms':report['recovery_to_ce_permission_s']*1e3,
 'longest_permissive_mr_envelope_us':longest*1e6,'g01_reference_delays_ms':[d*1e3 for d in delay]},indent=2))
