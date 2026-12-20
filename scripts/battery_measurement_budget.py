"""Verify exported switched divider and bound an explicit passive RC scenario.
ADC, FET, leakage and assembly accuracy remain separate qualification work.
"""
from pathlib import Path
import hashlib,json,re,math
from sexp import loads,child,children
root=Path(__file__).resolve().parents[1]
net=root/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
tree=loads(net.read_text());pins={}
for group in children(child(tree,'nets'),'net'):
 for node in children(group,'node'):pins[child(node,'ref')[1],child(node,'pin')[1]]=child(group,'name')[1]
expected={('R28','1'):'VBAT_SENSE_SW',('R28','2'):'BAT_ADC',('R29','1'):'BAT_ADC',('R29','2'):'GND',
 ('C18','1'):'BAT_ADC',('C18','2'):'GND',('Q1','2'):'VBAT_PROTECTED',('Q1','3'):'VBAT_SENSE_SW',
 ('Q1','1'):'SENSE_GATE',('Q2','1'):'BAT_SENSE_EN',('Q2','2'):'GND',('Q2','3'):'SENSE_GATE',
 ('R26','1'):'VBAT_PROTECTED',('R26','2'):'SENSE_GATE',('R27','1'):'BAT_SENSE_EN',('R27','2'):'GND',
 ('U1','7'):'BAT_ADC',('U1','22'):'BAT_SENSE_EN'}
assert all(pins[k]==v for k,v in expected.items()),[(k,pins.get(k),v) for k,v in expected.items() if pins.get(k)!=v]
parts={child(c,'ref')[1]:c for c in children(child(tree,'components'),'comp')}
for ref in ['R28','R29']:assert child(parts[ref],'value')[1]=='100k 1%'
assert child(parts['C18'],'value')[1]=='100n 16V X7R'
header=root/'firmware/bluetooth/main/battery_monitor.h'
settle=int(re.search(r'BATTERY_SETTLE_MS (\d+)u',header.read_text())[1])
# Independent initial tolerance and TCR factors, as used by selected Yageo RC.
factor_hi=1.01*(1+100e-6*65);factor_lo=.99*(1-100e-6*65)
rhi=100000*factor_hi;rlo=100000*factor_lo
ratio_lo=rlo/(rlo+rhi);ratio_hi=rhi/(rhi+rlo)
# X7R initial +10%, temperature +15%; capacitance increase under bias/aging
# not modeled. This is a declared component scenario, not an analog guarantee.
c_scenario=100e-9*1.10*1.15
tau_scenario=(rhi/2)*c_scenario
remaining_fraction=math.exp(-settle/1000/tau_scenario)
paths=[Path(__file__),net,header,root/'docs/datasheets/murata-grm188r71c104ka01.pdf',root/'docs/datasheets/yageo-rc-series.pdf']
report={'status':'SWITCHED_DIVIDER_NETS_AND_PASSIVE_SCENARIO_PASS','design_ready':False,
 'critical_pins_checked':len(expected),'nominal_divider':.5,'resistor_temperature_scenario_c':[-40,85],
 'divider_ratio_range':[ratio_lo,ratio_hi],'nominal_x2_conversion_scale_error_fraction':[2*ratio_lo-1,2*ratio_hi-1],
 'battery_voltage_scenario_max_v':4.25,'adc_voltage_scenario_max_v':4.25*ratio_hi,
 'nominal_tau_ms':5.,'capacitance_scenario_nf':c_scenario*1e9,
 'tau_scenario_max_ms':tau_scenario*1000,'firmware_settle_ms':settle,
 'passive_step_residual_fraction':remaining_fraction,
 'not_proven':['MOSFET switching, leakage, input clamp/injection and off-state behavior',
 'ADC sample capacitor kickback, input loading, noise and absolute accuracy',
 'Tolerance correlation, capacitor combined environment and complete analog transient',
 'Pack-specific warning threshold, SOC, battery current and full player off-state current'],
 'source_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(root/'hardware/rev-c/reports/battery-measurement-budget.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['source_sha256','not_proven']},indent=2))
