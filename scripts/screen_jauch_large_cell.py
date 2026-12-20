"""Read a saved manufacturer catalogue and native PCB; print a conditional screen.

Uses KiCad's bundled Python. Does not change the PCB or qualify any battery.
"""
from pathlib import Path
import hashlib
import html
import json
import re
import pcbnew as k

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/research/sources/jauch-large-thin-2026-10-22'
PCB = ROOT / 'hardware/pwm-draft/hyottoko-player-draft.kicad_pcb'


def catalogue_rows(text):
    starts = list(re.finditer(r'<div id="artDet_\d+" class="tableRow artikel[^\"]*">', text))
    rows = []
    for index, match in enumerate(starts):
        stop = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        block = text[match.start():stop].split('<div class="moreInfo">')[0]
        spans = re.findall(r'<span[^>]*>(.*?)</span>', block, flags=re.S)
        values = [html.unescape(re.sub('<[^>]+>', '', s)).strip() for s in spans]
        values = [value for value in values if value]
        if len(values) != 6:
            raise ValueError(('Unreviewed catalogue structure', values))
        model = values[0]
        capacity, volts, thickness, width, length = [float(v.replace(',', '')) for v in values[1:]]
        rows.append(dict(model=model, capacity_mAh=capacity, voltage_V=volts,
                         nominal_T_W_L_mm=[thickness, width, length]))
    assert rows, 'No manufacturer rows parsed'
    assert len({r['model'] for r in rows}) == len(rows)
    return rows


def main():
    rows = catalogue_rows((SOURCE / 'manufacturer-series.html').read_text())
    thin = [r for r in rows if r['nominal_T_W_L_mm'][0] <= 3.3 and
            min(r['nominal_T_W_L_mm'][1:]) <= 52.7 and
            max(r['nominal_T_W_L_mm'][1:]) <= 84]
    selected = next(r for r in rows if r['model'] == 'LP305166JH')
    assert selected['nominal_T_W_L_mm'] == [3.0, 51.0, 68.0]
    board = k.LoadBoard(str(PCB))
    areas = []
    missing = []
    for footprint in board.GetFootprints():
        footprint.BuildCourtyardCaches()
        area = footprint.GetCourtyard(k.F_CrtYd).Area() / 1e12
        if area:
            areas.append({'reference': footprint.GetReference(), 'front_courtyard_area_mm2': area})
        else:
            missing.append(footprint.GetReference())
    total = sum(r['front_courtyard_area_mm2'] for r in areas)
    # Raster drawing on page 1, visually reviewed: body max 68 x 51.5 mm,
    # thickness max 2.8 mm delivery / 3.0 mm after charge, wires 70 +/- 3 mm.
    # These values come from the drawing, not OCR or the nominal HTML table.
    width, length = 51.5, 68.0
    interior = 84 * 52.7
    available = interior - width * length
    result = {
        'battery_selected': False,
        'scope': 'Catalogue screen and necessary area condition for a strict one-face placement model only',
        'catalogue_row_count': len(rows), 'thin_nominal_rectangle_candidates': thin,
        'model': selected,
        'datasheet_page1_drawing_visual_transcription': {
            'body_max_T_W_L_after_charge_mm': [3.0, 51.5, 68.0],
            'body_max_T_delivery_mm': 2.8,
            'wire_length_mm': [70, 3], 'wire': 'AWG28 UL3302',
            'dimensions_over_cycle_life_established': False,
        },
        'published_pack_discharge_limit_A': 1.2,
        'published_pack_charge_limit_A': .6,
        'published_charge_temperature_C': [10, 45],
        'pack_max_body_dimensions_after_charge_documented': True,
        'pack_swelling_over_cycle_life_verified': False,
        'retail_to_individual_in_Russia_verified': False,
        'placement_assumptions': [
            'Interior is the optimistic 84 x 52.7 mm rectangle, ignoring corner radii, supports and screws',
            'Manufacturer drawing max 68 x 51.5 mm body reserves its full projection; no allowance for wires',
            'Every counted front courtyard must stay inside the rectangle and outside battery projection',
            'Counted courtyards cannot overlap; rear parts and alternative Z stacking are not studied',
        ],
        'interior_rectangle_area_mm2': interior,
        'battery_max_body_projection_area_mm2': width * length,
        'ideal_remaining_area_mm2': available,
        'native_front_courtyard_total_area_mm2': total,
        'strict_one_face_model_area_deficit_mm2': total - available,
        'strict_one_face_model_necessary_area_condition_passes': total <= available,
        'footprints_with_front_courtyard': len(areas),
        'footprints_without_front_courtyard': sorted(missing),
        'courtyards': sorted(areas, key=lambda r: -r['front_courtyard_area_mm2']),
        'limits': [
            'Not a proof that every possible redesign is physically impossible',
            'Courtyard is an assembly rule envelope; it is not a solid component body',
            'No packing, routing, RF, Z, tolerance, temperature or full power simulation performed here',
            'Body maxima after charging are documented; no life-cycle swelling or wire routing is qualified',
        ],
        'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in [PCB, SOURCE / 'manufacturer-series.html',
                                    SOURCE / 'lp305166jh-248237-current.pdf', Path(__file__)]},
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
