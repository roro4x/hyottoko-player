"""Review actual bulk-cap topology using explicitly non-guaranteed bias allowances."""
from pathlib import Path
import json, hashlib
from sexp import loads, children, child

ROOT = Path(__file__).resolve().parents[1]
net_path = ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
netlist = loads(net_path.read_text())
components = {child(c,'ref')[1]: c for c in children(child(netlist,'components'),'comp')}
nets = {}
for net in children(child(netlist,'nets'),'net'):
    for node in children(net,'node'):
        nets[child(node,'ref')[1],child(node,'pin')[1]] = child(net,'name')[1]

# Coarse conservative readings of the selected manufacturer's typical curves.
# These multipliers do not establish guaranteed joint voltage/temp/age bounds.
scenarios = [
    ('charger_battery_local', ['C2','C20'], 'VBAT_PROTECTED', 4.25, .50),
    ('converter_input_local', ['C4','C19'], 'VSYS', 4.50, .50),
    ('charger_output_local', ['C3'], 'VSYS', 4.50, .50),
    ('converter_output_local', ['C6','C7'], '+3V3', 3.465, .60),
]
rows = []
for name, refs, net, voltage, dc_factor in scenarios:
    for ref in refs:
        comp = components[ref]
        fields = {child(f,'name')[1]:f[-1] for f in children(child(comp,'fields'),'field')}
        assert fields['MPN']=='GRM21BR61A106KE19L', ref
        assert child(comp,'value')[1]=='10u 10V X5R', ref
        assert nets[ref,'1']==net and nets[ref,'2']=='GND', ref
    nominal_uf = 10*len(refs)
    rows.append(dict(name=name,references=refs,rail=net,voltage_scenario_v=voltage,
                     nominal_uf=nominal_uf,dc_bias_retention_allowance=dc_factor,
                     model_uf=nominal_uf*.90*.85*dc_factor*.80*.90,
                     guaranteed_effective_capacitance=False))

# TI specifies nominal capacitor choices, not a general joint worst-case model.
assert rows[0]['nominal_uf']<=47 and rows[0]['model_uf']>4.7
assert rows[1]['model_uf']>4.7
assert rows[3]['nominal_uf']>=10
report = {
    'status':'PASS', 'design_ready':False, 'hardware_tested':False,
    'scenarios':rows,
    'usb_input':{'reference':'C1','mpn':'GRM21BR71E475KA73L','nominal_uf':4.7,
                 'voltage_scenario_v':5.5,'dc_bias_retention_allowance':.60,
                 'ac_retention_allowance':.60,
                 'model_uf':4.7*.90*.85*.60*.60*.90,
                 'guaranteed_effective_capacitance':False,
                 'local_max_body_height_mm':1.40},
    'allowances':{'initial_retention':.90,'temperature_retention':.85,
                  'small_signal_ac_retention_allowance':.80,'aging_retention_allowance':.90},
    'charger_output_nominal_common_rail_uf':30,
    'charger_output_note':'C3+C4+C19 share VSYS. TPS input pair must be local to U3; C3 local to U2. Interconnect impedance not modelled.',
    'converter_output_note':'20uF local nominal versus TI recommended nominal 10uF. Remote C8/C11 not counted as local converter output capacitors. No guaranteed effective stability minimum inferred.',
    'local_z_budget_mm':{'pcb_top':1.53,'solder_allowance':.10,'body_max':1.35,
                         'top':2.98,'roof':4.50,'nominal_gap':1.52},
    'limits':['Typical DC/AC curves are not guaranteed limits; joint temperature/bias/aging behaviour unqualified',
              'Aging multiplier is a design allowance, not a datasheet lifetime guarantee',
              'No ESR/ESL, loop stability, trace impedance, inrush or load transient simulation/measurement',
              'The X5R operating limit is 85C; actual PCB temperature remains unmeasured',
              'Local Z only; complete XY placement, stencil/land review, assembly and enclosure still open'],
    'sources':{'selected_curve_pdf':'docs/datasheets/murata-grm21br61a106ke19.pdf',
               'selected_curve_pages':[2,3],
               'bq24074_capacitor_pin_guidance_page':8,'bq24074_out_regulation_page':12,
               'tps63031_capacitor_guidance_page':12},
    'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                     [Path(__file__),net_path,ROOT/'docs/datasheets/murata-grm21br61a106ke19.pdf',
                      ROOT/'docs/datasheets/bq24074.pdf',ROOT/'docs/datasheets/tps63031.pdf']},
}
assert child(components['C1'],'value')[1]=='4.7u 25V X7R'
assert child(components['C1'],'footprint')[1]=='Capacitor_SMD:C_0805_2012Metric'
assert nets['C1','1']=='VBUS' and nets['C1','2']=='GND'
assert report['usb_input']['model_uf']>1
(ROOT/'hardware/rev-c/reports/power-capacitance-budget.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
