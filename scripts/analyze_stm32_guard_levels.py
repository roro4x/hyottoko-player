"""Static level/leakage scenarios; not an analog brownout simulation."""
from pathlib import Path
import json,hashlib

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/research/sources/stm32-guard-interface-2026-10-22'

if __name__=='__main__':
    tolerance=(1+.01)*(1+65*100e-6)-1
    r10max=10000*(1+tolerance);r47max=47000*(1+tolerance)
    r47min=47000*(1-tolerance);r68max=68000*(1+tolerance)
    old=json.loads((ROOT/'hardware/reports/charging-temperature-budget.json').read_text())
    reference=old['selected_resistor_tcr_scenario']['reference_min_loaded_a']
    # Additional allocations: gate ICC10, translator ICCA3, DIR II2,
    # gate input5, translator partial-power input2 (all uA).
    extra_uA=10+3+2+5+2
    reference_static_uA=reference*1e6-extra_uA
    reference_sensitivity_uA=reference_static_uA-50
    # 2uA is the LVC1T45 Ioff/IOZ limit; allow another 2uA as a
    # separately labelled PCB/input-leakage scenario while MCU is off.
    telemetry_power_off_V=(2+2)*1e-6*r47max
    inhibit_hiz_V=5e-6*r10max
    telemetry_high_load_uA=(3.465-.1)/r47min*1e6+5
    ce_source_at_VIH_uA=(4.35-1.4)/r68max*1e6
    ce_sink_limit_uA=10+10  # U903 Ioff + BQ CE IIH tested at VIH1.4V
    checks={
        'inhibit_hiz_below_0_3V':inhibit_hiz_V<.3,
        'telemetry_off_below_0_3V':telemetry_power_off_V<.3,
        'telemetry_output_load_below_100uA':telemetry_high_load_uA<100,
        'translator_A_high_above_VIH':2.475-.1>1.7,
        'translator_A_low_below_VIL':.1<.7,
        'gate_Y_high_above_U903_VIH':2.475-.1>1.7,
        'gate_Y_low_below_U903_VIL':.1<.7,
        'B_high_above_MCU_0_7VDD':3.0-.1>.7*3.0,
        'B_low_below_MCU_0_3VDD':.1<.3*3.0,
        'CE_pullup_source_at_VIH_above_sink_bound':ce_source_at_VIH_uA>ce_sink_limit_uA,
        'U903_VOL_below_CE_VIL':.1<.4,
        'reference_above_65uA_with_extra_50uA_sensitivity':reference_sensitivity_uA>65,
    }
    assert all(checks.values()),checks
    report=dict(status='STATIC_INTERFACE_SCENARIOS_PASS',full_power_ramp_qualified=False,
      electronics_temperature_scenario_C=[-40,85],resistor_total_bound_fraction=tolerance,
      inhibit_default_hiz_V=inhibit_hiz_V,
      telemetry_off_V_with_2uA_board_reserve=telemetry_power_off_V,
      telemetry_high_load_uA=telemetry_high_load_uA,
      translator_A_high_min_V=2.375,translator_A_VIH_V=1.7,
      CE_source_at_1_4V_uA=ce_source_at_VIH_uA,CE_sink_bound_at_threshold_uA=ce_sink_limit_uA,
      previous_reference_min_uA=reference*1e6,new_reference_load_allocation_uA=extra_uA,
      reference_static_remaining_uA=reference_static_uA,
      reference_remaining_with_additional_50uA_sensitivity=reference_sensitivity_uA,
      additional_reference_load_at_65uA_boundary=reference_static_uA-65,
      checks=checks,
      limits=['ICC maxima apply at stated test inputs; the extra 50uA is an engineering sensitivity, not a guaranteed bound on all intermediate input conditions',
              'Schmitt gate threshold table gives discrete VCC points; no interpolated 2.5V numerical threshold margin is claimed',
              'Ioff/isolation states use a rail at GND; intermediate supplies, reference collapse, edges and all charger dynamics require separate analysis',
              'BQ CE IIH10uA bound is used at VIH1.4V only, not extrapolated as a constant at all voltages',
              'MCU/PCB leakage reserve is a model allocation; unpowered silicon and contamination have not been measured',
              'No full battery-temperature, sensor mounting or USB total-current qualification'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'hardware/reports/charging-temperature-budget.json']})
    (OUT/'level-scenario.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
