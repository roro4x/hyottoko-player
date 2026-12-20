"""Apply only exact, documented passive selections to current projects."""
from pathlib import Path
import json
from sexp import children

ROOT = Path(__file__).resolve().parents[1]

def apply_selected_passives(parts, schematic):
    symbols = {next(p[2] for p in children(s, 'property') if p[1]=='Reference'): s
               for s in children(schematic, 'symbol')}
    for filename, prefix in [('chipdip-resistors.json', 'R'), ('chipdip-capacitors.json', 'C')]:
        data = json.loads((ROOT/'docs/research/sources'/filename).read_text())
        _apply(parts, symbols, data, prefix)

def _apply(parts, symbols, data, prefix):
    selected = {offer['value']: offer for offer in data['offers']}
    for part in parts:
        if not part['reference'].startswith(prefix) or part['value'] not in selected:
            continue
        if part['reference'] not in symbols:
            continue
        offer = selected[part['value']]
        assert part['footprint'] == offer.get('footprint', data['common']['footprint']), part['reference']
        rating = offer.get('qualification', 'Yageo RC_L 1%, 100ppm/C' if prefix=='R' else 'Murata X7R 10%; lifecycle/effective capacitance qualification open')
        qualification = (f"{rating}; ChipDip {offer['sku']} checked {data['date']}; "
                         f"MOQ {offer['minimum_order_quantity']}; physical qualification open")
        part.update(mpn=offer['mpn'], qualification=qualification)
        props = {p[1]: p for p in children(symbols[part['reference']], 'property')}
        props['MPN'][2] = offer['mpn']
        props['Qualification'][2] = qualification
        props['Datasheet'][2] = offer.get('datasheet_url', data['datasheet']['url'])
