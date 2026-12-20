"""Review conservative combined rail-load scenarios; retain solver evidence losslessly."""
from pathlib import Path
import json, hashlib, gzip, shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'simulation/combined-load-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
n=json.loads((OUT/'native-input.json').read_text())
sources=[Path(__file__),OUT/'native-input.json',ROOT/'scripts/run_ngspice_shared.py',ROOT/'docs/research/sources/sd-load-budget-2026-10-22/transcend-microsd-class10.pdf',ROOT/'docs/research/sources/sd-load-budget-2026-10-22/sda-physical-layer-v3p01.pdf']
assert n['load_budget']['total_high_load_a_scenario']==.63
for rel,h in {**n['source_sha256'],**n['artifact_sha256']}.items():
    assert sha(ROOT/rel)==h,rel
def load(p):
    a=np.loadtxt(p,skiprows=1)
    assert np.isfinite(a).all() and np.all(np.diff(a[:,0])>=0)
    assert abs(a[-1,0]-.0009)<1e-12
    return a
def metrics(a):
    t=a[:,0]; result={}
    for name,lo,hi in [('pre',450,490),('rise',500,550),('high',550,690),('fall',700,750),('post',850,900)]:
        ix=(t>=lo*1e-6)&(t<=hi*1e-6); tt=t[ix]; duration=tt[-1]-tt[0]
        mean=lambda y:float(np.trapezoid(y[ix],tt)/duration)
        result[name]={'interval_us':[lo,hi], 'VOUT_min_v':float(a[ix,2].min()),'VOUT_max_v':float(a[ix,2].max()),
            'VOUT_mean_v':mean(a[:,2]),'VSYS_min_v':float(a[ix,1].min()),
            'IL_min_a':float(a[ix,3].min()),'IL_max_a':float(a[ix,3].max()),'IL_rms_a':mean(a[:,3]**2)**.5,
            'negative_IL_below_minus10mA_time_fraction':mean((a[:,3]<-.01).astype(float)),
            'source_mean_current_a':mean(-a[:,4]),'source_peak_current_a':float((-a[ix,4]).max())}
    return result
def plot(ax,a,col,label):
    y=-a[:,col] if col==4 else a[:,col];step=max(1,len(y)//1500); count=len(y)//step
    b=y[:count*step].reshape(count,step);start=np.arange(count)*step
    ix=np.unique(np.r_[start+b.argmin(axis=1),start+b.argmax(axis=1),len(y)-1])
    ax.plot(a[ix,0]*1e6,y[ix],lw=.7,label=label)
rows=[];fig,axes=plt.subplots(3,2,figsize=(12,9),layout='constrained')
for col,c in enumerate(n['cases']):
    ep=OUT/(c['name']+'.execution.json'); e=json.loads(ep.read_text())
    assert not e['error_messages'] and not e['controlled_exit_events']
    assert all(v==0 for v in e['command_status'].values()) and e['deck_sha256']==sha(ROOT/c['deck'])
    raw=OUT/(c['name']+'.dat'); packed=OUT/(c['name']+'.dat.gz')
    if raw.exists():
        assert sha(raw)==e['output_sha256']
        with raw.open('rb') as f,gzip.open(packed,'wb',compresslevel=6) as dest:shutil.copyfileobj(f,dest)
        with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
        raw.unlink()
    with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==e['output_sha256']
    a=load(packed);assert a.shape[1]==5
    m=metrics(a);row={**c,'samples':len(a),'windows':m,
        'all_checked_window_VOUT_within3p0_3p6':all(w['VOUT_min_v']>=3 and w['VOUT_max_v']<=3.6 for w in m.values()),
        'whole_IL_minmax_a':[float(a[:,3].min()),float(a[:,3].max())],
        'whole_source_current_max_a':float((-a[:,4]).max()),
        'high_window_source_peak_below0p8A_reference':m['high']['source_peak_current_a']<=.8}
    for r,field in [(0,2),(1,4),(2,3)]:plot(axes[r,col],a,field,'new scenario')
    axes[0,col].set_title(c['name']+f"; Vin={c['vin_v_scenario']} V")
    axes[0,col].set(xlim=(450,900),ylim=(3.2,3.4))
    axes[1,col].axhline(.8,color='#b91c1c',ls='--',lw=.8,label='0.8 A battery reference');axes[1,col].legend(fontsize=8)
    for r in range(3):axes[r,col].set(xlabel='Time, us',ylabel=['VOUT, V','Source current, A','IL, A'][r]);axes[r,col].grid(alpha=.2)
    rows.append(row);sources.extend([ep,packed,OUT/(c['name']+'.log')])
fig.suptitle('TPS63031: 0.20 -> 0.63 -> 0.20 A combined rail capacity scenario\nTypical isolated macro-model; battery, charger, efficiency and physical qualification remain open',fontsize=11)
for ext in ['png','svg']:fig.savefig(OUT/('combined-comparison.'+ext),dpi=150)
report={'design_ready':False,'cases':rows,'limits':n['scope'],
    'load_budget':n['load_budget'], 'comparison_scope':'No coupled battery/PCM/charger or EN-aware ESP32/SD model; 0.8A is a reference rating, not a simulated protection trip.',
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources}}
(OUT/'combined-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps([{ 'name':c['name'],'samples':c['samples'],'checked_band':c['all_checked_window_VOUT_within3p0_3p6'],
    'VOUT_range':[min(w['VOUT_min_v'] for w in c['windows'].values()),max(w['VOUT_max_v'] for w in c['windows'].values())],
    'high_source_a':c['windows']['high']['source_mean_current_a'],'high_source_peak_a':c['windows']['high']['source_peak_current_a'],'whole_source_peak_a':c['whole_source_current_max_a'],'IL':c['whole_IL_minmax_a']} for c in rows],indent=2))
