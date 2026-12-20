"""Reproducible static sensitivity study; does not qualify a battery or startup."""
from pathlib import Path
import json
import math

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/research/sources/stm32-wired-power-2026-10-22'


def calculate():
    # All reserves below are engineering hypotheses, not application maxima.
    fixed = dict(mcu=40.0, spi_sd=120.0, oscillator=3.5,
                 codec_iovdd_vsys=5.0, other=10.0, ldo_ground=2.0)
    rows = []
    for audio in (30.0, 100.0, 170.0):
        rail_ma = sum(fixed.values()) + audio
        power = 3.3 * rail_ma / 1000
        for efficiency in (.75, .85, .95):
            for terminal_v in (3.0, 3.2, 3.5, 3.8, 4.2):
                # Voltage is already loaded, at the converter input.
                current_a = power / (efficiency * terminal_v) + .001
                residual = (current_a - .001) * terminal_v * efficiency - power
                assert abs(residual) < 1e-12
                rows.append(dict(audio_1v8_mA=audio, rail_3v3_mA=rail_ma,
                                 output_power_W=power, efficiency=efficiency,
                                 converter_input_loaded_V=terminal_v,
                                 battery_current_mA=current_a * 1000,
                                 illustrative_source_R_ohm=.25,
                                 required_open_source_V=terminal_v + current_a * .25,
                                 source_path_heat_W=current_a ** 2 * .25,
                                 static_current_below_mA={str(limit): current_a * 1000 <= limit
                                                         for limit in (200, 320, 350, 500, 600)},
                                 ldo_pass_heat_W=(3.3 - 1.8) * audio / 1000,
                                 balance_residual_W=residual))
    assert len(rows) == 45
    assert math.isclose(rows[0]['rail_3v3_mA'], 210.5)
    assert math.isclose(rows[-1]['rail_3v3_mA'], 350.5)
    # Independent reverse calculation at the lowest loaded input.
    limits = []
    for efficiency in (.75, .85, .95):
        for limit in (200, 320, 350, 500, 600):
            rail_budget = (limit / 1000 - .001) * 3.0 * efficiency / 3.3 * 1000
            limits.append(dict(battery_limit_mA=limit, loaded_input_V=3.0,
                               efficiency=efficiency, rail_budget_mA=rail_budget,
                               available_audio_1v8_mA=rail_budget - sum(fixed.values())))
    return dict(status='STATIC_SENSITIVITY_ONLY', battery_selected=False,
                guaranteed_application_bound=False, startup_simulated=False,
                rail_V=3.3, fixed_reserves_mA=fixed,
                audio_scenarios_mA=[30, 100, 170],
                audio_170_interpretation='150mA analog source-capacity example plus approximately 20mA digital PRB peak, TI p40; not an operating maximum',
                ldo_ground_interpretation='2mA reserve; datasheet typical at 300mA output, not a maximum at our load',
                converter_auxiliary_current_reserve_mA=1,
                assumptions='Efficiency, resistance and all load reserves require qualification; oscillator alone uses its published maximum under stated conditions',
                rows=rows, reverse_limits=limits,
                limitations=['No inrush, capacitor charging, SD transient, thermal or PCM dynamics',
                             'No runtime or full temperature/age guarantee',
                             'Input voltage is loaded voltage, not open-circuit state of charge',
                             'Current below a limit alone does not qualify a protected battery'])


if __name__ == '__main__':
    report = calculate()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'power-scenario.json').write_text(json.dumps(report, indent=2) + '\n')
    for row in report['rows']:
        if row['converter_input_loaded_V'] == 3.0:
            print(f"audio={row['audio_1v8_mA']:g}mA eta={row['efficiency']:.2f} "
                  f"rail={row['rail_3v3_mA']:g}mA battery={row['battery_current_mA']:.2f}mA")
