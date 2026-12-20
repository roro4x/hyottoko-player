"""Verify exported standalone guard against independent pin/polarity invariants.
Static checks and truth table, not a circuit or transient simulation.
"""
from pathlib import Path
import json,hashlib
from sexp import loads,child,children
r=Path(__file__).resolve().parents[1];h=r/'hardware/blocks/temperature_guard'
intent=json.loads((h/'connectivity.json').read_text())
n=loads((h/'reports/temperature-guard.net').read_text());actual={}
for net in children(child(n,'nets'),'net'):
 for node in children(net,'node'):actual[child(node,'ref')[1],child(node,'pin')[1]]=child(net,'name')[1]
# PCB netlist intentionally omits off-board parts. Check remote probe against
# the actual schematic pin/wire/label geometry instead of pretending it is fitted.
sch=loads((h/'hyottoko-temperature-guard.kicad_sch').read_text())
sensor=next(s for s in children(sch,'symbol') if any(p[1]=='Reference' and p[2]=='TH901' for p in children(s,'property')))
from schematic_connections import labelled_pins
for pin,net in labelled_pins(sch,'TH901').items():actual['TH901',pin]=net
errors=[];count=0
for p in intent:
 if p['reference'].startswith('#'):continue
 for pin,want in p['pins'].items():
  got=actual.get((p['reference'],pin))
  if want is None:
   if got and not got.startswith('unconnected-'):errors.append(f'Unexpected connection {p["reference"]}.{pin}: {got}')
  else:
   count+=1
   if got!=want:errors.append(f'Contract {p["reference"]}.{pin}: {got} != {want}')
critical={
 ('U901','1'):'TEMP_WINDOW_OK',('U901','2'):'GND',('U901','3'):'TEMP_HOT',('U901','4'):'TEMP_COLD',('U901','5'):'VBUS',('U901','6'):'TEMP_WINDOW_OK',
 ('U902','1'):'TEMP_READY',('U902','2'):'GND',('U902','3'):'TEMP_WINDOW_OK',('U902','5'):'TEMP_REF',('U902','6'):'VBUS',
 ('U904','2'):'TEMP_READY',('U904','3'):'GND',('U904','4'):'TEMP_READY_FAST',('U904','5'):'TEMP_REF',
 ('U903','2'):'TEMP_READY_FAST',('U903','3'):'GND',('U903','4'):'CHG_DISABLE',('U903','5'):'TEMP_REF',
 ('D901','1'):'TEMP_REF',('D901','2'):'GND',('R901','1'):'VBUS',('R901','2'):'TEMP_REF',
 ('R902','1'):'TEMP_REF',('R902','2'):'GUARD_NTC',('R908','1'):'TEMP_REF',('R908','2'):'TEMP_READY',
 ('R903','1'):'GUARD_NTC',('R903','2'):'TEMP_HOT',('R904','1'):'TEMP_HOT',('R904','2'):'GND',
 ('R905','1'):'GUARD_NTC',('R905','2'):'TEMP_COLD',('R906','1'):'TEMP_COLD',('R906','2'):'GND',
 ('R907','1'):'VBUS',('R907','2'):'TEMP_WINDOW_OK',
 ('R909','1'):'VBUS',('R909','2'):'CHG_DISABLE',('TH901','1'):'GUARD_NTC',('TH901','2'):'GND',('J902','1'):'GUARD_NTC',('J902','2'):'GND'}
for key,want in critical.items():
 if actual.get(key)!=want:errors.append(f'Critical {key}: {actual.get(key)} != {want}')
values={child(c,'ref')[1]:child(c,'value')[1] for c in children(child(n,'components'),'comp')}
component_footprints={child(c,'ref')[1]:child(c,'footprint')[1] for c in children(child(n,'components'),'comp') if child(c,'footprint')}
expected_footprints={'U901':'Hyottoko:TI_DDC0006A','U902':'Hyottoko:TI_DBV0006A',
 'U903':'Hyottoko:TI_DBV0005A','U904':'Hyottoko:TI_DBV0005A','D901':'Hyottoko:TI_DBZ0003A'}
for ref,want in expected_footprints.items():
 if component_footprints.get(ref)!=want:errors.append(f'Package {ref}: {component_footprints.get(ref)} != {want}')
expected_values={'R901':'3.3k 1%','R902':'10k 1%','R903':'130k 1%','R904':'100k 1%','R905':'294k 1%','R906':'100k 1%','R907':'100k 1%','R908':'47k 1%','R909':'68k 1%'}
for ref,want in expected_values.items():
 if values.get(ref)!=want:errors.append(f'Resistor {ref}: {values.get(ref)} != {want}')
# Inspect physical pin types: a push-pull replacement must fail this check.
libs={child(p,'part')[1]:p for p in children(child(n,'libparts'),'libpart')}
logic=libs['SN74LVC1G06_DBV'];output=next(p for p in children(child(logic,'pins'),'pin') if child(p,'num')[1]=='4')
if child(output,'type')[1]!='open_collector':errors.append('CE inverter is not open drain')
for name in ['SN74LVC1G06_DBV','SN74LVC1G17_DBV']:
 pins={child(p,'num')[1] for p in children(child(libs[name],'pins'),'pin')}
 if pins!={'1','2','3','4','5'}:errors.append(f'Physical NC/pin set missing in {name}')
if child(sensor,'on_board')[1]!='no':errors.append('Remote NTC incorrectly placed on PCB')
# Nominal static probe fault cases from KCL; input current omitted here only.
parallel=1/(1/230000+1/394000)
def probe_voltage(resistance):
 effective=parallel if resistance is None else (0 if resistance==0 else 1/(1/parallel+1/resistance))
 v=2.5*effective/(10000+effective)
 return v*100000/230000,v*100000/394000
cases={}
for name,resistance,expected_ok in [('room_25c',10000,True),('probe_open',None,False),('probe_short',0,False),('cold_0c',27700,False),('hot_45c',4908.929,False)]:
 a,b=probe_voltage(resistance);good=a>.403 and b<.397
 if good!=expected_ok:errors.append(f'Static fault case {name}: {good} != {expected_ok}')
 cases[name]={'ina_v':a,'inb_v':b,'window_ok':good,'charge_disable_after_logic_settled':not good}
# Worst static logic margins; normal powered high-Z leakage is explicitly a
# design allowance rather than a separately guaranteed LVC1G06 datasheet limit.
resistor_tolerance=(1+.01)*(1+65*100e-6)-1
ready_high_min=2.475-47000*(1+resistor_tolerance)*(5e-6+.3e-6)
ce_high_min=4.35-68000*(1+resistor_tolerance)*(10e-6+10e-6)
logic_report={'ready_high_min_v':ready_high_min,'ready_low_max_v':.4,
 'schmitt_high_comparison_bound_v':1.92,'schmitt_low_comparison_bound_v':.56,
 'buffer_high_min_v':2.475-.1,'buffer_low_max_v':.1,
 'inverter_vih_v':1.7,'inverter_vil_v':.7,
 'ce_high_min_v_with_10ua_output_allowance':ce_high_min,'ce_low_max_v_at_100ua':.1,
 'ce_max_low_load_a':5.5/(68000*(1-resistor_tolerance))+1e-6,'ce_vih_v':1.4,'ce_vil_v':.4,
 'supervisor_reference_release_max_v':2.33*1.015*1.025,'minimum_healthy_reference_v':2.475,
 'reset_delay_ct_open_ms':[12,20,28],
 'resistor_bound_fraction_with_tcr':resistor_tolerance,
 'bounds_scope':'Initial 1% plus 100ppm/C over -40..85C, excluding aging/assembly. Healthy supply only. Schmitt comparison conservatively uses neighbouring 2.3/3V table entries; normal OD leakage 10uA is an allowance. Startup/brownout not proved.'}
assert ready_high_min>1.92 and .4<.56 and 2.375>1.7 and .1<.7
assert ce_high_min>1.4 and logic_report['ce_max_low_load_a']<100e-6
assert logic_report['supervisor_reference_release_max_v']<2.475
budget=json.loads((r/'hardware/reports/charging-temperature-budget.json').read_text())
if budget['proposed_nominal_components']['reference_feed_ohm']!=3300:errors.append('Thermal model uses different reference feed')
erc=json.loads((h/'reports/erc.json').read_text());violations=[v for s in erc['sheets'] for v in s['violations']]
if violations or erc.get('ignored_checks'):errors.append('Guard ERC has violations or ignored rules')
main_h=r/'hardware/rev-c'
main=json.loads((main_h/'connectivity.json').read_text())
main_net=loads((main_h/'reports/hyottoko-bt-rev-c.net').read_text());integrated={}
for net in children(child(main_net,'nets'),'net'):
 for node in children(net,'node'):integrated[child(node,'ref')[1],child(node,'pin')[1]]=child(net,'name')[1]
main_guard=loads((main_h/'temperature_guard.kicad_sch').read_text())
for pin,net in labelled_pins(main_guard,'TH901').items():integrated['TH901',pin]=net
integration_critical=dict(critical)
integration_critical.update({('U2','1'):'CHG_TS_BIAS',('U2','4'):'CHG_DISABLE',('R31','1'):'CHG_TS_BIAS',('R31','2'):'GND',('J2','1'):'VBAT_PROTECTED',('J2','2'):'GND'})
for key,want in integration_critical.items():
 if integrated.get(key)!=want:errors.append(f'Integrated critical {key}: {integrated.get(key)} != {want}')
main_values={child(c,'ref')[1]:child(c,'value')[1] for c in children(child(main_net,'components'),'comp')}
main_footprints={child(c,'ref')[1]:child(c,'footprint')[1] for c in children(child(main_net,'components'),'comp') if child(c,'footprint')}
for ref,want in expected_footprints.items():
 if main_footprints.get(ref)!=want:errors.append(f'Integrated package {ref}: {main_footprints.get(ref)} != {want}')
for ref,want in {**expected_values,'R31':'10k 1%'}.items():
 if main_values.get(ref)!=want:errors.append(f'Integrated resistor {ref}: {main_values.get(ref)} != {want}')
if integrated.get(('U2','1'))==integrated.get(('TH901','1')):errors.append('IC TS biases the independent probe')
native_ts_bias_v=[72e-6*10000*(1-resistor_tolerance),78e-6*10000*(1+resistor_tolerance)]
assert native_ts_bias_v[0]>.330 and native_ts_bias_v[1]<2.0
integrated_ok=all(integrated.get(key)==want for key,want in integration_critical.items())

paths=['scripts/selected_passives.py','docs/research/sources/chipdip-resistors.json','docs/research/sources/chipdip-capacitors.json','scripts/build_temperature_guard.py','scripts/check_temperature_guard.py','scripts/charging_temperature_budget.py','scripts/schematic_connections.py','scripts/build_bluetooth_revision.py','hardware/rev-c/temperature_guard.kicad_sch','hardware/rev-c/power.kicad_sch','hardware/rev-c/reports/hyottoko-bt-rev-c.net',str((h/'hyottoko-temperature-guard.kicad_sch').relative_to(r)),str((h/'reports/temperature-guard.net').relative_to(r))]
report={'status':'PASS' if not errors else 'FAIL','connected_pins_checked':count,'independent_critical_pins':len(critical),'resistor_values_checked':len(expected_values),'erc_violations':len(violations),'ignored_erc_rules':erc.get('ignored_checks',[]),'static_probe_cases':cases,'healthy_supply_logic':logic_report,'integrated_in_rev_c':integrated_ok,'integrated_critical_pin_checks':len(integration_critical),'native_ts_bias_range_v_with_tcr':native_ts_bias_v,'hardware_tested':False,'design_ready':False,'errors':errors,'source_sha256':{p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in paths},'scope':'Netlist/pin types/nominal fault polarity and healthy-rail margins only; not SPICE, startup, thermal coupling, RF, mechanics or charger qualification'}
(h/'reports/guard-check.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));raise SystemExit(bool(errors))
