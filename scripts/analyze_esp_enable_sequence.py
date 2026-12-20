"""Replay a saved VOUT into native R8/C10; identify limits of the startup load surrogate."""
from pathlib import Path
import json,hashlib,csv
import numpy as np
from scipy.signal import lfilter
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/esp-enable-replay';OUT.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
net=ROOT/'hardware/pwm-draft/hyottoko-player-draft.net';tree=loads(net.read_text())
pins={(child(p,'ref')[1],child(p,'pin')[1]):child(n,'name')[1] for n in children(child(tree,'nets'),'net') for p in children(n,'node')}
assert {pins['R8','1'],pins['R8','2']}=={'+3V3','ESP_EN'}
assert {pins['C10','1'],pins['C10','2']}=={'GND','ESP_EN'} and pins['U1','8']=='ESP_EN'
bom=ROOT/'hardware/pwm-draft/bom-draft.csv';parts={r['Reference']:r for r in csv.DictReader(bom.open())}
assert parts['R8']['MPN']=='RC0603FR-0710KL' and parts['C10']['MPN']=='GRM188R71C105KA12D'
trace=ROOT/'simulation/pwm-operating-study/tight-reference.dat.gz'
e=ROOT/'simulation/pwm-operating-study/tight-reference.execution.json'
import gzip
with gzip.open(trace,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==json.loads(e.read_text())['output_sha256']
a=np.loadtxt(trace,skiprows=1);t=a[:,0];v=a[:,2]
assert np.isfinite(a).all() and abs(t[-1]-.0009)<1e-12
rows=[]
for resistance in [9900.,10100.]:
    for capacitance in [.3e-6,.6e-6,.9e-6,1.1e-6]:
        grids=[]
        for dt in [1e-6,.25e-6]:
            tt=np.arange(0,.0009+dt/2,dt); vv=np.interp(tt,t,v)
            alpha=np.exp(-dt/(resistance*capacitance))
            # Exact recurrence for a linear input on each uniform interval.
            k=1-resistance*capacitance/dt*(1-alpha)
            drive=np.r_[0,(1-alpha)*vv[:-1]+k*np.diff(vv)]
            en=lfilter([1],[1,-alpha],drive)
            grids.append((tt,en))
        coarse,fine=grids
        diff=float(np.max(np.abs(np.interp(coarse[0],fine[0],fine[1])-coarse[1])))
        def crossing(threshold):
            ix=np.flatnonzero(fine[1]>=threshold)
            if len(ix):return float(fine[0][ix[0]])
            # Explicit diagnostic extension: VOUT held at final sample, not a coupled startup solve.
            end=float(fine[1][-1]);last=float(v[-1])
            return float(t[-1]+resistance*capacitance*np.log((last-end)/(last-threshold)))
        rows.append({'R_ohm_scenario':resistance,'C_effective_f_scenario':capacitance,
            'EN_at900us_v':float(fine[1][-1]),'EN_at450us_v':float(np.interp(.00045,fine[0],fine[1])),
            'EN_max_through900us_v':float(fine[1].max()),'time_to0p6V_s_with_constant_tail':crossing(.6),
            'time_to0p75_final_VOUT_s_with_constant_tail':crossing(.75*v[-1]),
            'coarse_fine_EN_max_difference_v':diff})
r={'design_ready':False,'native_parts':{k:parts[k] for k in ['R8','C10']},'cases':rows,
    'scope':['Open-loop replay of saved VOUT; no new TPS63031 solve, no feedback of EN into the load',
        'Effective capacitances are engineering sensitivity scenarios, not manufacturer guaranteed minimums',
        'External R8/C10 only; EN leakage, internal circuitry, power-cycle residual charge and flash/SD behavior unqualified',
        'After900us VOUT is held at its last sample solely to estimate RC crossing times',
        '0.6V is the ESP32 CHIP_PU maximum shutdown-low level; release inside the undefined band is not predicted',
        'The earlier 0.2A startup sink represents an abstract total load and must not be called actual ESP32 startup consumption'],
    'official_reference_urls':['https://documentation.espressif.com/esp32_datasheet_en.html','https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html'],
    'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),net,bom,trace,e]}}
(OUT/'enable-replay-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'EN_at900us_range_v':[min(x['EN_at900us_v'] for x in rows),max(x['EN_at900us_v'] for x in rows)],
    'to0p6V_ms_range':[min(x['time_to0p6V_s_with_constant_tail'] for x in rows)*1e3,max(x['time_to0p6V_s_with_constant_tail'] for x in rows)*1e3],
    'grid_difference_max_v':max(x['coarse_fine_EN_max_difference_v'] for x in rows)},indent=2))
