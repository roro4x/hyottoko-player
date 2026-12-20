"""Reproduce the battery-first candidate screen, not a device qualification.

Inputs contain published dimensions/ratings and explicitly assumed load budgets.
No firmware, CAD or historical evidence is changed by this script.
"""
from pathlib import Path
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/research/sources/battery-first-2026-10-23"
INPUT = OUT / "selection.json"


def main():
    data = json.loads(INPUT.read_text())
    assumptions = data["assumptions"]
    outer = data["enclosure_mm"]
    assert outer == [86, 54.7, 4.9], "The enclosure requirement must be retained"
    eta = assumptions["conversion_efficiency"]
    fraction = assumptions["usable_energy_fraction"]
    iq = assumptions["extra_battery_current_mA"] / 1000
    assert 0 < eta <= 1 and 0 < fraction <= 1
    inside_xy = [v - 2 * assumptions["side_wall_mm"] for v in outer[:2]]
    battery_geometry = []
    for battery in data["batteries"]:
        assert data["charger_current_upper_scenario_mA"] < battery["maximum_charge_mA"]
        length, width, thickness = battery["published_envelope_max_LWT_mm"]
        fits_xy = any(
            x <= inside_xy[0] and y <= inside_xy[1]
            for x, y in [(length, width), (width, length)]
        )
        z_remaining = {
            name: outer[2] - 2 * panel - thickness
            - assumptions["battery_fixation_mm"]
            for name, panel in [
                ("nominal_panels", assumptions["panel_nominal_mm"]),
                ("thicker_panel_scenario", assumptions["panel_scenario_max_mm"]),
                ("0p55mm_panels_scenario", 0.55),
            ]
        }
        battery_geometry.append(dict(
            battery=battery["id"], body_fits_xy_only=fits_xy,
            unallocated_z_mm=z_remaining,
            full_assembly_fit_proven=False,
            exclusions=["wires/connectors", "lifetime expansion", "panel deflection",
                        "actual FDM tolerances", "jack/USB retention", "PCB placement"],
        ))

    cases = []
    for battery in data["batteries"]:
        # A single illustrative energy derating includes all usable-capacity losses.
        # It is not measured capacity at the selected cutoff or temperature.
        energy_Wh = battery["capacity_used_for_estimate_mAh"] / 1000
        energy_Wh *= battery["nominal_V"] * fraction * eta
        vbat = battery["modeled_low_loaded_V"]
        for arch in data["architectures"]:
            powers = {
                mode: sum(arch[key].values()) / 1000 * arch["regulated_input_V"]
                for mode, key in [
                    ("average_low", "average_low_blocks_mA"),
                    ("average_high", "average_high_blocks_mA"),
                    ("peak_design", "peak_design_blocks_mA"),
                    ("stress", "stress_blocks_mA"),
                ]
            }
            currents = {k: 1000 * (p / (eta * vbat) + iq) for k, p in powers.items()}
            for mode, power in powers.items():
                # Verify units and conservation at the battery/load interface.
                recovered = (currents[mode] / 1000 - iq) * eta * vbat
                assert abs(recovered - power) < 1e-12
            runtime = {
                mode: (energy_Wh / eta) / (powers[mode] / eta + iq * battery["nominal_V"])
                for mode in ("average_low", "average_high")
            }
            cases.append(dict(
                battery=battery["id"], architecture=arch["id"],
                power_W=powers, modeled_battery_current_mA=currents,
                illustrative_runtime_hours=runtime,
                four_hour_load_budget_W=(energy_Wh / eta / 4
                                         - iq * battery["nominal_V"]) * eta,
                peak_within_published_current=currents["peak_design"] <= battery["continuous_current_mA"],
                peak_within_design_target=currents["peak_design"] <= battery["design_battery_current_target_mA"],
                stress_within_published_current=currents["stress"] <= battery["continuous_current_mA"],
                charging_ideal_CC_lower_bound_h=battery["capacity_nom_mAh"] / battery["charger_candidate_mA"],
                current_limit_is_cell_only=battery["id"] == "A320",
                qualification="CONDITIONAL_BUDGET_ONLY_NOT_MEASURED",
            ))
    lookup = {(r["battery"], r["architecture"]): r for r in cases}
    # Negative controls prevent accidentally presenting every combination as viable.
    assert not lookup["R130", "VS_SD"]["peak_within_published_current"]
    assert lookup["R130", "VS_NAND"]["peak_within_design_target"]
    assert lookup["R310", "VS_SD"]["peak_within_design_target"]
    assert not lookup["R310", "VS_SD"]["stress_within_published_current"]
    assert outer[2] - 2 * assumptions["panel_nominal_mm"] - 4.3 < 0
    report = dict(
        status="ANALYTICAL_CANDIDATE_SCREEN_PASS", hardware_validated=False,
        full_CAD_validated=False, charger_qualified=False,
        procurement_of_complete_pair_in_RF_confirmed=False,
        primary_core_RF_retail_cards_found=True,
        input_sha256=hashlib.sha256(INPUT.read_bytes()).hexdigest(),
        assumptions=assumptions, geometry=battery_geometry, cases=cases,
    )
    (OUT / "budget-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    with (OUT / "pair-comparison.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["rank", "battery", "architecture", "avg_W_low", "avg_W_high",
                         "design_peak_battery_mA", "stress_battery_mA",
                         "runtime_h_short", "runtime_h_long", "status"])
        for pair in data["ranked_pairs"]:
            row = lookup[pair["battery"], pair["architecture"]]
            runtime = row["illustrative_runtime_hours"].values()
            values = [row["power_W"]["average_low"], row["power_W"]["average_high"],
                      row["modeled_battery_current_mA"]["peak_design"],
                      row["modeled_battery_current_mA"]["stress"], min(runtime), max(runtime)]
            writer.writerow([pair["rank"], pair["battery"], pair["architecture"],
                             *[round(v, 4) for v in values], row["qualification"]])
    print(json.dumps(dict(status=report["status"], battery_candidates=len(battery_geometry),
                          combinations=len(cases), ranked_pairs=len(data["ranked_pairs"])), indent=2))


if __name__ == "__main__":
    main()
