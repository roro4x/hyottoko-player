"""Static sensitivity scenario, not a qualified BM83 Source current model."""
from pathlib import Path
import json
import math
import hashlib

ROOT = Path(__file__).resolve().parents[1]
rail_V = 3.3
source_R = .25
iq = .001
rows = []
for bt_mA in [100, 150, 200]:
    load_mA = bt_mA + 40 + 120 + 10
    power = rail_V * load_mA / 1000
    for efficiency in [.75, .85, .95]:
        for battery_V in [3.0, 3.2, 3.5, 3.8, 4.2]:
            b = battery_V + source_R * iq
            c = power / efficiency + battery_V * iq
            discriminant = b*b - 4*source_R*c
            assert discriminant > 0
            current = 2*c / (b + math.sqrt(discriminant))
            terminal_V = battery_V - current*source_R
            residual = (current-iq)*terminal_V*efficiency - power
            assert abs(residual) < 1e-12
            rows.append(dict(BM83_scenario_mA=bt_mA, total_rail_load_mA=load_mA,
                             battery_open_circuit_V=battery_V, assumed_efficiency=efficiency,
                             source_current_mA=current*1000, terminal_V=terminal_V,
                             within_320mA_static_limit=current <= .320,
                             power_balance_residual_W=residual))
report = {
    'status': 'STATIC_SCENARIOS_CALCULATED', 'battery_selected': False,
    'guaranteed_power_bound': False,
    'assumptions': {'rail_V': rail_V, 'STM32_reserve_mA': 40, 'SPI_SD_reserve_mA': 120,
                    'other_rail_reserve_mA': 10, 'source_R_ohm': source_R, 'source_iq_A': iq},
    'BM83_scenarios_are_manufacturer_maxima': False,
    'scenarios': rows,
    'limits': ['100mA BM83 and 40mA MCU are engineering hypotheses, not verified application maxima',
               'Efficiency and resistance are assumed, not guaranteed across components/cell/temperature/age',
               'No startup, radio bursts, SD transients, PCM protection or USB power-path dynamics',
               'A row below 320mA does not qualify AKY0300 or establish runtime'],
    'source_sha256': {str(Path(__file__).relative_to(ROOT)): hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
}
out = ROOT/'docs/research/sources/stm32-bm83-feasibility-2026-10-22/power-scenario.json'
out.write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps([row for row in rows if row['BM83_scenario_mA']==100 and row['assumed_efficiency']==.85],indent=2))
