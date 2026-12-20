"""Compare ngspice traces with passive closed-form reference and plot nominal case."""
from pathlib import Path
import hashlib,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/button-rc'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'model-input.json').read_text());exe=json.loads((OUT/'button-rc.execution.json').read_text())
assert exe['output_exists'] and not exe['error_messages'] and not exe['controlled_exit_events']
assert all(v==0 for v in exe['command_status'].values())
assert exe['output_sha256']==sha(OUT/'button-rc.dat') and exe['deck_sha256']==sha(OUT/'button-rc.cir')
data=np.loadtxt(OUT/'button-rc.dat',skiprows=1);t=data[:,0];results=[]
assert np.all(np.diff(t)>=0) and t[-1]>=.0009
for i,p in enumerate(r['simulated_cases']):
 gpio,contact=data[:,1+2*i],data[:,2+2*i]
 on=(t>100.005e-6)&(t<400e-6);steady=(t>350e-6)&(t<390e-6)
 peak=np.max((gpio-contact)[on]/p['Rs']*1000)
 # Finite control edge and adaptive output sampling can slightly lower the recorded maximum.
 assert .97*p['peak_mA']<peak<1.005*p['peak_mA'],(i,peak,p['peak_mA'])
 low=float(np.mean(gpio[steady]));assert abs(low-p['low_V'])<2e-5
 close=100.005e-6;opening=400.015e-6
 a=np.flatnonzero((t>=close)&(t<400e-6)&(gpio<=.25*p['VDD']))[0]
 z=np.flatnonzero((t>=opening)&(gpio>=.75*p['VDD']))[0]
 press=(t[a]-close)*1e6;release=(t[z]-opening)*1e6
 assert abs(press-p['press_to_VIL_us'])<.15 and abs(release-p['release_to_VIH_us'])<.2
 results.append({'case':i,'measured_peak_mA':float(peak),'measured_low_V':low,
                 'press_to_VIL_us':float(press),'release_to_VIH_us':float(release)})
fig,(ax,bx)=plt.subplots(2,1,figsize=(9,5),layout='constrained')
i=len(r['simulated_cases'])-1;p=r['simulated_cases'][i];v=data[:,1+2*i];c=data[:,2+2*i]
ax.plot(t*1e6,v,color='#0f766e');ax.axhline(.25*p['VDD'],ls=':',color='#92400e',label='VIL scenario');ax.axhline(.75*p['VDD'],ls='--',color='#64748b',label='VIH scenario')
ax.set(ylabel='GPIO, V',title='Nominal 10 kOhm / 330 Ohm / 10 nF; ideal switch');ax.legend(fontsize=8)
bx.plot(t*1e6,(v-c)/p['Rs']*1000,color='#be185d');bx.set(xlabel='Time, us',ylabel='Contact current, mA')
for a in [ax,bx]:a.grid(alpha=.18)
for ext in ['png','svg']:fig.savefig(OUT/('transient.'+ext),dpi=170)
report={'design_ready':False,'status':'PASSIVE_RC_CORNERS_AND_NGSPICE_REFERENCE_PASS',
        'analytical_corners':64,'ngspice_cases':len(results),'results':results,'envelope':r['envelope'],
        'limitations':r['assumptions'],
        'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'model-input.json',
             OUT/'button-rc.cir',OUT/'button-rc.dat',OUT/'button-rc.execution.json']}}
(OUT/'transient-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'analytical_corners':64,'ngspice_cases':len(results),'envelope':r['envelope']},indent=2))
