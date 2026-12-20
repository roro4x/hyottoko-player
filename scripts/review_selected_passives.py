from pathlib import Path
import sys,json,csv,math,hashlib,os
os.chdir(Path(__file__).resolve().parents[1])
sys.path.insert(0,'scripts')
from sexp import loads,children,child
root=Path('.'); rows=list(csv.DictReader(open('hardware/rev-c/bom-draft.csv')))
n=loads(Path('hardware/rev-c/reports/hyottoko-bt-rev-c.net').read_text())
components={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')}
missing_passives=[p['reference'] for p in rows if p['reference'].startswith(('R','C')) and not p['mpn']]
assert not missing_passives, missing_passives
result=[]
for filename in ['chipdip-resistors.json','chipdip-capacitors.json']:
 data=json.loads((root/'docs/research/sources'/filename).read_text())
 for offer in data['offers']:
  fitted=[p for p in rows if p['mpn']==offer['mpn']]
  assert fitted,offer['mpn']
  for p in fitted:
   c=components[p['reference']]
   fields={child(f,'name')[1]:f[-1] for f in children(child(c,'fields'),'field')}
   assert fields['MPN']==offer['mpn'],p['reference']
   assert child(c,'footprint')[1]==offer.get('footprint',data['common']['footprint']),p['reference']
   assert child(c,'value')[1]==offer['value'],p['reference']
  buy=max(offer['minimum_order_quantity'],math.ceil(len(fitted)/offer['order_multiple'])*offer['order_multiple'])
  result.append({'mpn':offer['mpn'],'sku':offer['sku'],'references':[p['reference'] for p in fitted],'fitted_quantity':len(fitted),'purchase_quantity':buy,'unit_price_rub':offer['unit_price_rub'],'purchase_cost_rub':buy*offer['unit_price_rub']})
report={'date':'2026-10-21','status':'PASS','verification':'MPNs, values and footprints read from native exported netlist and compared to current purchasing BOM; no hardware tests','missing_resistor_capacitor_mpns':missing_passives,'populated_references':sum(x['fitted_quantity'] for x in result),'unique_mpns':len(result),'rows':result,'selected_items_purchase_cost_rub':sum(x['purchase_cost_rub'] for x in result),'delivery_excluded':True,'whole_player_cost':False,'design_ready':False}
Path('hardware/rev-c/reports/selected-passives.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
