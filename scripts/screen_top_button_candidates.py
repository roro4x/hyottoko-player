"""Analytic button candidate screen; electrical corners and rigid pusher geometry only."""
from pathlib import Path
import hashlib, itertools, json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/research/sources/top-button-study-2026-10-22'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
native = json.loads((OUT / 'native-model-check.json').read_text())
kmr = native['models'][0]['bbox_xyz_mm']
assert abs(kmr[5] - 1.9) < .01, kmr
fcu, solder, roof, old_tip, nominal_h = 1.52, .10, 4.50, 3.17, 1.90
# +/-0.2 is a sensitivity assumption here, not visually qualified current OEM tolerance.
corners = []
for h in [1.7, 1.9, 2.1]:
    top = fcu + solder + h
    corners.append({'height_mm': h, 'actuator_top_z_mm': top,
                    'roof_gap_mm': roof - top,
                    'old_pusher_overlap_mm': max(0, top - old_tip),
                    'overlap_after_existing_0p1_upward_clearance_mm': max(0, top-old_tip-.1)})
electrical = []
for r in [10000, 2200]:
    # Supply 3.0..3.6 and resistor +/-2.01% are deliberately stated engineering scenarios.
    currents = [v/(r*(1+e)+contact) for v,e,contact in
                itertools.product([3.0,3.6], [-.0201,.0201], [0,.1])]
    electrical.append({'pullup_ohm': r, 'min_current_mA': min(currents)*1000,
                       'max_current_mA': max(currents)*1000,
                       'five_held_max_current_mA': 5*max(currents)*1000,
                       'nominal_RC_10nF_us': r*.01,
                       'standard_KMR2_1mA_requirement_met_in_scenario': min(currents)>=.001})
assert not electrical[0]['standard_KMR2_1mA_requirement_met_in_scenario']
assert electrical[1]['standard_KMR2_1mA_requirement_met_in_scenario']
assert all(c['old_pusher_overlap_mm']>0 for c in corners)
prior = {}
for rel in ['hardware/layout-study/artifact-manifest.json',
            'hardware/oem-edge-usb-study/artifact-manifest.json',
            'mechanical/five-screw-case-study/artifact-manifest.json']:
    files = json.loads((ROOT/rel).read_text())['files']
    for name, digest in files.items():
        assert sha(ROOT/name) == digest, name
    prior[rel] = len(files)
report = {'design_ready': False, 'replacement_adopted': False,
          'pts841_side_actuation_direct_vertical_coupling': False,
          'nominal_KMR2_roof_gap_mm': roof-(fcu+solder+nominal_h),
          'nominal_old_pusher_interference_mm': fcu+solder+nominal_h-old_tip,
          'mechanical_sensitivity': corners, 'electrical_corners': electrical,
          'assumptions': {'fcu_z_mm': fcu, 'solder_allowance_mm': solder,
                          'roof_z_mm': roof, 'old_pusher_tip_z_mm': old_tip,
                          'height_sensitivity_plus_minus_mm': .2,
                          'supply_scenario_V': [3.0,3.6], 'resistor_scenario_fraction': .0201,
                          'contact_resistance_ohm': [0,.1]},
          'limits': ['No overtravel limit qualified; electrical travel is not maximum permitted compression',
                     'No PCB deflection, solder-height tolerance or FDM error model',
                     '2200 ohm is a proposed electrical option, not a BOM modification',
                     'Retail exact order and updated drawing visual verification remain open'],
          'prior_manifests_unchanged': prior,
          'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in [
              ROOT/'mechanical/build_closed_case_study.py', ROOT/'hardware/rev-c/bom-draft.csv',
              OUT/'native-model-check.json', ROOT/'docs/datasheets/ck-kmr2-lcsc.pdf',
              ROOT/'docs/datasheets/ck-pts820-lcsc.pdf']}}
(OUT/'candidate-screen.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
