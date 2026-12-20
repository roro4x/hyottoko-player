"""Deterministic design calculations. Currents are scenarios, not measurements."""
from pathlib import Path
import json,math
R=Path(__file__).resolve().parents[1]
ri=8870;rt=rb=100000;cap=100e-9
report={
 'status':'legacy BT draft; protected pack not selected; wired audio power not included',
 'charger':{'r_iset_ohm':ri,'nominal_fast_charge_ma':890/ri*1000,'range_from_ki_min_max_and_1pct_resistor_ma':[797/(ri*1.01)*1000,975/(ri*.99)*1000],'usb_input_default':'USB100; actual battery current may be reduced by input, thermal and DPPM loops','warning':'Do not infer charger rating from resistor alone. Battery limits and thermal design remain gates.'},
 'adc':{'divider_ohm':[rt,rb],'at_battery_4v2_adc_v':4.2*rb/(rt+rb),'divider_current_when_enabled_ua':4.2/(rt+rb)*1e6,'worst_1pct_ratio':[rb*.99/(rt*1.01+rb*.99),rb*1.01/(rt*.99+rb*1.01)],'rc_settling_5tau_ms':5*(rt*rb/(rt+rb))*cap*1000,'firmware_wait_ms':50,'warning':'ESP32 ADC attenuation/calibration must be configured. Vbat is not a precise fuel gauge. Review power-off transient injection.'},
 'runtime_scenarios':[],
 'height':{'case_mm':4.9,'panels_nominal_mm':[.6,.6],'inner_height_nominal_mm':3.7,'pcb_top_target_mm':1.55,'module_max_above_pcb_mm':2.55,'module_top_mm':4.1,'lid_inner_mm':4.3,'nominal_remaining_top_clearance_mm':.2,'warning':'This is a nominal budget; PCB bow, solder, printing tolerances and USB underhang are not yet included.'}
}
for capacity in [400,450,500]:
 for current in [60,80,100,120]:
  report['runtime_scenarios'].append({'capacity_mah':capacity,'usable_fraction_assumed':.8,'battery_average_ma':current,'hours':round(.8*capacity/current,3)})
assert report['adc']['rc_settling_5tau_ms']<report['adc']['firmware_wait_ms']
assert report['adc']['at_battery_4v2_adc_v']<2.5
(R/'hardware/rev-a/reports/power-budget.json').write_text(json.dumps(report,indent=2)+'\n')
print('Charger range mA',report['charger']['range_from_ki_min_max_and_1pct_resistor_ma'])
print('ADC 5 tau ms',report['adc']['rc_settling_5tau_ms'])
print('Nominal top clearance mm',report['height']['nominal_remaining_top_clearance_mm'])
