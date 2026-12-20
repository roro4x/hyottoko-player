"""Record current source, vendor PDF and KiCad outputs without claiming hardware proof."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[1];h=r/'hardware/blocks/temperature_guard';main=r/'hardware/rev-c'
for path in [h/'reports/guard-check.json',h/'reports/native-footprints.json',main/'reports/connectivity-check.json',main/'reports/selected-passives.json',main/'reports/power-capacitance-budget.json',main/'reports/charger-current-budget.json',main/'reports/power-switch-check.json',main/'reports/usb-landpattern-check.json']:
 report=json.loads(path.read_text());assert not report.get('errors') and report.get('status','PASS')=='PASS',path
 for source,sha in report.get('source_sha256',{}).items():assert hashlib.sha256((r/source).read_bytes()).hexdigest()==sha,source
check=json.loads((h/'reports/guard-check.json').read_text());assert check['integrated_in_rev_c']
for path,sha in check['source_sha256'].items():assert hashlib.sha256((r/path).read_bytes()).hexdigest()==sha,path
files=[r/'scripts'/name for name in ['build_temperature_guard.py','build_ti_guard_footprints.py','check_temperature_guard.py','check_guard_footprints.py','charging_temperature_budget.py','schematic_connections.py','build_bluetooth_revision.py','native_schematic.py','sexp.py','collect_guard_artifacts.py','selected_passives.py','review_selected_passives.py','power_capacitance_budget.py','verify_connectivity.py','charger_current_budget.py','check_power_switch.py','check_usb_footprint.py']]
files += [h/name for name in ['hyottoko-temperature-guard.kicad_sch','connectivity.json','reports/temperature-guard.net','reports/temperature-guard.pdf','reports/package-review.json','reports/native-footprints.json','reports/guard-check.json']]
files += list((h/'libraries/Hyottoko.pretty').glob('*.kicad_mod'))
files += [main/name for name in ['hyottoko-bt-rev-c.kicad_sch','power.kicad_sch','controller.kicad_sch','storage_controls.kicad_sch','temperature_guard.kicad_sch','connectivity.json','bom-draft.csv','reports/hyottoko-bt-rev-c.net','reports/hyottoko-bt-rev-c.pdf','reports/connectivity-check.json','reports/selected-passives.json','reports/power-capacitance-budget.json','reports/charger-current-budget.json','reports/power-switch-check.json','reports/usb-landpattern-check.json']]
files += [r/'docs/datasheets'/name for name in ['tlv6710.pdf','lm4040-n.pdf','tps3808.pdf','sn74lvc1g06.pdf','sn74lvc1g17.pdf','semitec-jt.pdf','bq24074.pdf','yageo-rc-series.pdf','murata-grm188r71c104ka01.pdf','murata-grm21br61a106ke19.pdf','murata-grm21br61e106ka73.pdf','murata-grm21br61e106ka73-curves.pdf','murata-grm21br61e106ka73-approval.pdf','tps63031.pdf','murata-grm21br71e475ka73.pdf','murata-grm188r71c105ka12.pdf','murata-grm188r71h103ka01.pdf','ck-pcm12smtr.pdf','gct-usb4500-drawing.pdf']]
files += [r/'docs/research/sources/mechanical-controls-offers.json',r/'docs/research/sources/chipdip-bluetooth-controls.json',main/'libraries/Hyottoko.pretty/SW_CK_PCM12SMTR_DRAFT.kicad_mod',r/'docs/research/sources/chipdip-temperature-guard.json',r/'docs/research/sources/chipdip-resistors.json',r/'docs/research/sources/chipdip-capacitors.json',r/'hardware/reports/charging-temperature-budget.json']
report={'date':'2026-10-21','kicad_cli':'10.0.7','standalone_reference_project':True,'integrated_in_rev_c':True,'hardware_tested':False,'design_ready':False,
 'files':{str(f.relative_to(r)):{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(files)},
 'scope':'Exact MPN offers, manufacturer lands, native KiCad sources/netlists and static checks only; no assembly/startup or temperature tests'}
(h/'reports/provenance.json').write_text(json.dumps(report,indent=2)+'\n')
print('Thermal guard + Rev C provenance recorded; hardware_tested=false')
