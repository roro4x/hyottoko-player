"""Chosen service connector and explicit external-battery assembly BOM.
This does not select or qualify the protected battery itself.
"""
from pathlib import Path
import json,csv
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'docs/research/sources/battery-connection/selection.json'
def selection():return json.loads(SOURCE.read_text())
def write_assembly_bom():
    data=selection();out=ROOT/'hardware/rev-c/battery-assembly-bom-draft.csv'
    rows=[{'reference':'BT1','value':'Protected 1S LiPo, factory AWG28 leads; pack MPN OPEN','mpn':'','quantity':1,'scope':'offboard protected battery','qualification':'Exact buyable pack, free-state/life dimensions, protection, current and lead OD unqualified'}]
    for part in data['offers']:
        rows.append({'reference':part['reference'],'value':part['mpn'],'mpn':part['mpn'],
          'quantity':part['fitted_quantity'],'scope':'on PCB (also in main BOM)' if part['reference']=='J2' else 'offboard harness',
          'qualification':f"ChipDip {part['sku']} checked 2026-10-22; wire OD, crimp, strain relief, tolerances and enclosure fit unqualified"})
    with out.open('w') as f:
        writer=csv.DictWriter(f,fieldnames=['reference','value','mpn','quantity','scope','qualification']);writer.writeheader();writer.writerows(rows)
