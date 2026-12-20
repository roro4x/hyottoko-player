"""Native LED land/net review and a conservative current-limiting bound.
Does not prove optical visibility or current at a guessed diode forward drop.
Run with KiCad's Python, after regenerating Rev C and the placement study.
"""
from pathlib import Path
import json,hashlib
import pcbnew as k
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1]
net_path=ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net'
source=ROOT/'docs/research/sources/status-led.json'
data=json.loads(source.read_text());n=loads(net_path.read_text())
parts={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')}
fields=lambda c:{child(f,'name')[1]:f[-1] for f in children(child(c,'fields'),'field')}
assert fields(parts['D1'])['MPN']=='KP-1608SURC'
assert child(parts['D1'],'footprint')[1]=='Hyottoko:LED_Kingbright_KP1608SURC'
assert fields(parts['R24'])['MPN']=='RC0603FR-072K2L' and child(parts['R24'],'value')[1]=='2.2k 1%'
nets={}
for net in children(child(n,'nets'),'net'):
    for nd in children(net,'node'):nets[child(nd,'ref')[1],child(nd,'pin')[1]]=child(net,'name')[1]
for pair,want in [(('D1','1'),'GND'),(('D1','2'),'LED_ANODE'),(('R24','1'),'LED_STATUS'),(('R24','2'),'LED_ANODE'),(('U1','33'),'LED_STATUS')]:
    assert nets[pair]==want,(pair,nets[pair])
fp_path=ROOT/'hardware/rev-c/libraries/Hyottoko.pretty/LED_Kingbright_KP1608SURC.kicad_mod'
fp=k.FootprintLoad(str(fp_path.parent),fp_path.stem);assert fp
def mm(v):return round(k.ToMM(v),6)
def xy(v):return [mm(v.x),mm(v.y)]
def check_lands(item):
    pads={p.GetNumber():p for p in item.Pads()};assert set(pads)=={'1','2'}
    for no,x in [('1',-.825),('2',.825)]:
        pad=pads[no];assert xy(pad.GetPosition())==[x,0]
        assert xy(pad.GetSize())==[.8,.8] and pad.GetAttribute()==k.PAD_ATTRIB_SMD
        assert all(pad.IsOnLayer(layer) for layer in [k.F_Cu,k.F_Paste,k.F_Mask])
    return pads
check_lands(fp)
board_path=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
board=k.LoadBoard(str(board_path));led=next(f for f in board.GetFootprints() if f.GetReference()=='D1')
assert led.GetFPID().GetLibItemName()==fp_path.stem
actual={p.GetNumber():p.GetNetname() for p in led.Pads()};assert actual=={'1':'GND','2':'LED_ANODE'}
led.SetOrientationDegrees(0);led.SetPosition(k.VECTOR2I(0,0));check_lands(led)
# Upper bound works even for a shorted LED; no unprovided low-current Vf
# minimum or luminous-intensity minimum is invented. Rail bound is a scenario.
rail_max=3.6;resistance_min=2200*.99*(1-100e-6*65)
current_max=rail_max/resistance_min
report={'status':'LED_LANDS_NETS_AND_CURRENT_LIMIT_PASS','design_ready':False,
 'scope':'Native library and partial-PCB pads plus exported schematic nets; current limit assumes 0..3.6V GPIO rail and resistor tolerance/TCR scenario, not whole-system simulation or optical proof',
 'mpn':'KP-1608SURC','functional_pad_map':{'1':'K / GND','2':'A / LED_ANODE'},
 'manufacturer_endpoint_number_revision_difference':data['polarity'],
 'native_lands':{'size_xy_mm':[.8,.8],'centers_x_mm':[-.825,.825],'gap_mm':.85},
 'maximum_body_mm_L_W_H':[1.7,.9,1.1],
 'current_scenario':{'rail_max_v':rail_max,'series_ohm':2200,'initial_tolerance':.01,'assumed_tcr_per_c':100e-6,'max_temperature_delta_from_25_c':65,'resistance_min_ohm':resistance_min,'led_short_upper_ma':current_max*1000,'resistor_short_upper_mw':rail_max*current_max*1000,'led_power_upper_mw_for_any_nonnegative_drop':rail_max**2/(4*resistance_min)*1000,'reference_current_ma_if_gpio_3p3_and_led_1p9':(3.3-1.9)/2200*1000,'reference_current_is_measured_or_guaranteed':False},
 'brightness_at_actual_current_qualified':False,'optical_path_and_printed_case_qualified':False,
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'scripts/status_led.py',source,fp_path,net_path,board_path,ROOT/'docs/datasheets/kingbright-kp-1608surc-v19a.pdf',ROOT/'docs/datasheets/kingbright-kp-1608surc-offer.pdf']}}
(ROOT/'hardware/rev-c/reports/status-led-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':report['status'],'maximum_height_mm':1.1,'short_upper_ma':current_max*1000,'optical_path_qualified':False},indent=2))
