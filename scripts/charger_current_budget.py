"""Audit current-setting passives in the native netlist; no USB/charge qualification."""
from pathlib import Path
import json, hashlib
from sexp import loads, children, child

ROOT=Path(__file__).resolve().parents[1]
net_path=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
n=loads(net_path.read_text())
components={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')}
nets={}
for net in children(child(n,'nets'),'net'):
 for node in children(net,'node'):
  nets[child(node,'ref')[1],child(node,'pin')[1]]=child(net,'name')[1]
expected={'R3':('8.66k 1%','RC0603FR-078K66L','CHG_ISET','GND'),
          'R4':('1.18k 1%','RC0603FR-071K18L','CHG_ILIM','GND'),
          'R7':('0R','RC0603JR-070RL','VSYS','REG_VINA')}
for ref,(value,mpn,a,b) in expected.items():
 c=components[ref]
 fields={child(f,'name')[1]:f[-1] for f in children(child(c,'fields'),'field')}
 assert child(c,'value')[1]==value and fields['MPN']==mpn,ref
 assert nets[ref,'1']==a and nets[ref,'2']==b,ref
assert nets['U2','5']=='GND' and nets['U2','6']=='USB_ILIM_MODE'
assert nets['R5','1']=='USB_ILIM_MODE' and nets['R5','2']=='GND'

# Deliberately wide resistor-temperature scenario relative to 25C. This does
# not assert an operating temperature range for the whole assembly.
tolerance=1.01*(1+100*100e-6)-1
r3=[8660*(1-tolerance),8660*(1+tolerance)]
r4=[1180*(1-tolerance),1180*(1+tolerance)]
assert 590<r3[0] and r3[1]<8900
assert 1100<r4[0] and r4[1]<8000
charge=[797/r3[1],975/r3[0]]
ilim=[1500/r4[1],1720/r4[0]]
assert ilim[1]<1.5
report={'status':'PASS','design_ready':False,'hardware_tested':False,
 'resistor_temperature_scenario_c':[-40,125], 'initial_plus_tcr_bound_fraction':tolerance,
 'r3_range_ohm':r3,'r4_range_ohm':r4,
 'nominal_programmed_charge_a':890/8660,
 'programmed_charge_factor_scenario_a':charge,
 'programmed_ilim_scenario_a':ilim,
 'current_netlist_mode':{'en2':'GND','en1':'USB_ILIM_MODE with R5 pull-down',
                        'default':'USB100','usb100_ic_input_limits_a':[.090,.095,.100],
                        'usb500_ic_input_limits_a':[.450,.475,.500],
                        'resistor_programmed_ilim_mode_reachable':False},
 'notes':['KISET factor bounds are from ISET-mode test conditions, no OUT load or active DPPM/thermal limit; not a guaranteed USB100 charging current',
          'In USB100 mode, the shared input limit supplies the load and charger; 103mA nominal programming does not imply 103mA battery charging',
          'EN2 is grounded: R4 is populated within recommended limits but does not select programmable-ILIM mode in current wiring',
          'Direct VBUS temperature-guard consumption is additional to BQ input current; USB100 IC mode alone does not prove total USB-current compliance',
          'R7 is a VINA filter jumper, not the main converter load path; manufacturer jumper resistance/current specifications replace a percentage tolerance',
          'No claim about acceptable battery charge current: exact protected battery still unselected',
          'Resistor aging, soldering change, source negotiation, input transients, heat and startup unqualified'],
 'sources':{'bq24074_pdf':'docs/datasheets/bq24074.pdf','recommended_resistor_ranges_page':10,
            'usb_input_limits_and_kilim_page':12,'kiset_and_termination_page':13,
            'resistor_pdf':'docs/datasheets/yageo-rc-series.pdf','resistor_electrical_page':5},
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__),net_path,ROOT/'docs/datasheets/bq24074.pdf',ROOT/'docs/datasheets/yageo-rc-series.pdf']}}
(ROOT/'hardware/rev-c/reports/charger-current-budget.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
