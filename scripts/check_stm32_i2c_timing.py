"""Check chosen Standard-mode TIMINGR against RM0351 setup/hold inequalities.
Conditional on edge/load assumptions, not an electrical bus simulation.
"""
from pathlib import Path
import json,re,csv
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-codec'
source=(ROOT/'firmware/stm32-wired/codec/codec_target.c').read_text()
timing=int(re.search(r'#define HY_I2C_TIMING UINT32_C\((0x[0-9a-f]+)\)',source).group(1),16)
assert 'I2C1->CR1=I2C_CR1_PE;' in source # analog ON, DNF0 as calculated here
presc=(timing>>28)&15;setup=(timing>>20)&15;hold=(timing>>16)&15
high=(timing>>8)&255;low=timing&255
rows=list(csv.DictReader((ROOT/'hardware/stm32-jack25/system-guard/bom-draft.csv').open()))
for ref in ['R104','R105']:
    row=next(r for r in rows if r.get('Reference',r.get('reference'))==ref)
    assert '2.2k' in row.get('Value',row.get('value',''))
cases=[]
for ppm in [-1000,0,1000]: # extra engineering sensitivity, not oscillator spec
    hz=79027200*(1+ppm/1e6);t=1e9/hz;tp=(presc+1)*t
    # RM0351 Fig392, analog filter50..260ns, Standard-mode tr<=1000ns,
    # tf<=300ns, setup>=250ns, hold>=0; data valid max3450ns.
    lower=(300-50-3*t)/tp
    upper=(3450-1000-260-4*t)/tp
    scldel=(setup+1)*tp;sdadel=hold*tp
    th=(high+1)*tp;tl=(low+1)*tp
    assert lower<=hold<=upper and scldel>=1250
    assert th>=4000 and tl>=4700
    # Ignoring sync/edges gives conservative upper frequency, not exact SCL.
    upper_hz=1e9/(th+tl);assert upper_hz<100000
    cases.append(dict(clock_sensitivity_ppm=ppm,kernel_hz=hz,presc_ns=tp,
        SDADEL_allowed=[lower,upper],SDADEL=hold,setup_ns=scldel,hold_counter_ns=sdadel,
        SCLH_counter_ns=th,SCLL_counter_ns=tl,SCL_upper_bound_hz=upper_hz,result='PASS'))
rise_ns=.8473*2200*1.01*400e-12*1e9
assert rise_ns<1000
report=dict(status='CONDITIONAL_I2C_TIMING_CHECK_PASS',TIMINGR=hex(timing),cases=cases,
    pullups_ohms=2200,pullup_tolerance_assumed_percent=1,load_scenario_pF=400,
    RC_rise_30_to_70_ns=rise_ns,
    limits=['Rise/fall limits and capacitance are assumptions until PCB/layout electrical analysis',
            'RC rise scenario omits leakage, pin capacitance allocation and nonlinear drivers',
            '+/-1000ppm is engineering sensitivity, not a sourced oscillator guarantee',
            'No guarantee of actual SCL rate, I/O sink levels, glitches or analog rails'])
(OUT/'i2c-timing-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
