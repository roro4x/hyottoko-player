"""Read saved copper with native connectivity; do not infer it from net names."""
from pathlib import Path
import json,hashlib,collections,re,math
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/layout-study'
pcb=OUT/'hyottoko-xy-study.kicad_pcb';board=k.LoadBoard(str(pcb));board.BuildConnectivity()
connection=board.GetConnectivity()
fps={f.GetReference():f for f in board.GetFootprints()}
def pad(key):
 ref,num=key;ps=[p for p in fps[ref].Pads() if p.GetNumber()==num];assert ps,key
 assert len({p.GetNetname() for p in ps})==1,key
 return ps[0]
def connected(start,with_uuids=False):
 todo=[pad(start)];seen=set();found=set()
 while todo:
  item=todo.pop();uid=item.m_Uuid.AsString()
  if uid in seen:continue
  seen.add(uid)
  if item.Type()==k.PCB_PAD_T:
   p=k.Cast_to_PAD(item);found.add((p.GetParentFootprint().GetReference(),p.GetNumber()))
  todo.extend(connection.GetConnectedItems(item))
 return (found,seen) if with_uuids else found
groups={
 'CHARGER_PGOOD':[('U1','4'),('U2','7'),('R11','2')],
 'CHARGER_CHARGING':[('U1','10'),('U2','9'),('R10','2')],
 'USB_CC1':[('J1','A5'),('R1','1')],
 'USB_CC2':[('J1','B5'),('R2','1')],
 'BATTERY_ADC':[('U1','7'),('R28','2'),('R29','1'),('C18','1')],
 'BATTERY_GATE':[('Q1','1'),('Q2','3'),('R26','2')],
 'BATTERY_SWITCHED':[('Q1','3'),('R28','1')],
 'BATTERY_ENABLE':[('U1','22'),('Q2','1'),('R27','1')],
 'SW_L1':[('U3','4'),('L1','1')],
 'SW_L2':[('U3','2'),('L1','2')],
 'VSYS':[('U3','5'),('C4','1'),('C19','1'),('R7','1'),('U2','10'),('U2','11'),('C3','1'),('R30','1')],
 'CHARGER_INPUT':[('TP901','1'),('U2','13'),('C1','1'),('J1','A4'),('J1','B9'),('J1','A9'),('J1','B4'),
  ('R901','1'),('R907','1'),('R909','1'),('U901','5'),('U902','6'),('C902','1'),('C903','1')],
 'CHARGER_BAT':[('U2','2'),('U2','3'),('C2','1'),('C20','1'),('J2','1'),('Q1','2'),('R26','1')],
 'CHARGER_OUTPUT':[('U2','10'),('U2','11'),('C3','1')],
 'CHARGER_ISET':[('U2','16'),('R3','1')],
 'REG_ENABLE':[('U3','6'),('R6','1'),('SW1','2')],
 'SWITCH_ON_FEED':[('R30','2'),('SW1','1')],
 'CHARGER_TS_BIAS':[('U2','1'),('R31','1')],
 'CHARGER_ILIM':[('U2','12'),('R4','1')],
 'CHARGER_USB_MODE':[('U2','6'),('R5','1')],
 'GUARD_REFERENCE':[('R901','2'),('D901','1'),('R902','1'),('U902','5'),('R908','1'),
  ('U904','5'),('U903','5'),('C901','1'),('C904','1'),('C905','1')],
 'GUARD_THERMISTOR':[('R902','2'),('J902','1'),('R903','1'),('R905','1')],
 'GUARD_HOT':[('R903','2'),('R904','1'),('U901','3')],
 'GUARD_COLD':[('R905','2'),('R906','1'),('U901','4')],
 'GUARD_WINDOW':[('U901','1'),('U901','6'),('R907','2'),('U902','3')],
 'GUARD_READY':[('U902','1'),('R908','2'),('U904','2')],
 'GUARD_FAST':[('U904','4'),('U903','2')],
 'GUARD_DISABLE':[('TP903','1'),('U903','4'),('R909','2'),('U2','4')],
 'BUTTON_VOL_DOWN':[('U1','11'),('SW6','1'),('SW6','2'),('R22','2'),('C16','1')],
 'BUTTON_VOL_UP':[('U1','12'),('SW7','1'),('SW7','2'),('R23','2'),('C17','1')],
 'BUTTON_PLAY':[('U1','15'),('SW5','1'),('SW5','2'),('R21','2'),('C15','1')],
 'BUTTON_NEXT':[('U1','14'),('SW4','1'),('SW4','2'),('R20','2'),('C14','1')],
 'BUTTON_PREV':[('U1','13'),('SW3','1'),('SW3','2'),('R19','2'),('C13','1')],
 'BUTTON_FILTER_GROUND':[('C8','2')]+[(f'C{i}','2') for i in range(13,18)],
 'LED_DRIVE':[('U1','33'),('R24','1')],
 'LED_ANODE':[('R24','2'),('D1','2')],
 'BUTTON_GROUND':[('C8','2')]+[(f'SW{i}',n) for i in range(3,8) for n in ['3','4']],
 'SD_SCK_SOURCE':[('U1','30'),('R12','1')],
 'SD_MOSI_SOURCE':[('U1','31'),('R13','1')],
 'SD_SCK':[('R12','2'),('J5','5')],
 'SD_MOSI':[('R13','2'),('J5','3'),('R25','2')],
 'SD_MISO':[('U1','32'),('J5','7'),('R15','2')],
 'SD_CS':[('U1','34'),('J5','2'),('R14','2')],
 'SD_DAT1':[('J5','8'),('R16','2')],
 'SD_DAT2':[('J5','1'),('R17','2')],
 'SD_DETECT':[('U1','9'),('J5','9'),('R18','2')],
 'ESP_RESET':[('U1','8'),('R8','2'),('C10','1'),('J3','5')],
 'ESP_BOOT':[('U1','21'),('R9','2'),('J3','6')],
 'UART_RX':[('U1','35'),('J3','3')],
 'UART_TX':[('U1','36'),('J3','4')],
 'MODULE_GROUND': [('U1',str(n)) for n in [1,2,27,38,39,40]+list(range(41,56))],
 'REG_VINA':[('U3','8'),('R7','2'),('C5','1')],
 'REG_OUT':[('U3','1'),('U3','10'),('C6','1'),('C7','1'),('U1','3'),('C8','1'),('C9','1'),('R8','1'),('R9','1'),('R19','1'),('R20','1'),('R21','1'),('R22','1'),('R23','1'),('J3','2'),('J5','4'),('C11','1'),('C12','1'),('R10','1'),('R11','1'),('R25','1')]+[(r,'1') for r in ['R14','R15','R16','R17','R18']],
 'MODULE_DECOUPLING':[('U1','3'),('C8','1'),('C9','1')],
 'GND_LOCAL':[('U3','3'),('U3','7'),('U3','9'),('U3','11'),('C4','2'),('C19','2'),
  ('C6','2'),('C7','2'),('C5','2'),('C8','2'),('C9','2'),
  ('U2','5'),('U2','8'),('U2','17'),('C1','2'),('C2','2'),('C20','2'),('C3','2'),('R3','2'),
  ('J1','A1'),('J1','B12'),('J1','A12'),('J1','B1'),('J1','SH'),('J2','2'),
  ('R6','2'),('R4','2'),('R5','2'),('R31','2'),('SW1','3'),
  ('U901','2'),('U902','2'),('U903','3'),('U904','3'),('D901','2'),('J902','2'),
  ('R904','2'),('R906','2'),('C10','2'),('D1','1'),('J3','1'),('J5','6'),('J5','10'),('J5','SH'),('C11','2'),('C12','2'),('C901','2'),('C902','2'),('C903','2'),('C904','2'),('C905','2'),('Q2','2'),('R27','2'),('R29','2'),('C18','2'),('R1','2'),('R2','2'),('TP902','1')]}
checks={}
for name,expected in groups.items():
 got=connected(expected[0]);missing=set(expected)-got
 assert not missing,(name,missing)
 nets={pad(key).GetNetname() for key in got}
 assert len(nets)==1,(name,nets)
 checks[name]={'expected_pads':[list(p) for p in expected],'connected_pads':len(got),'net':next(iter(nets)),'status':'PASS'}
remaining_expected={('U1','4'):'USB_PGOOD_N',('U1','10'):'CHARGE_N',('U2','7'):'USB_PGOOD_N',('U2','9'):'CHARGE_N',('R10','1'):'+3V3',('R10','2'):'CHARGE_N',('R11','1'):'+3V3',('R11','2'):'USB_PGOOD_N',('R25','1'):'+3V3',('R25','2'):'SD_MOSI',('TP901','1'):'VBUS',('TP902','1'):'GND',('TP903','1'):'CHG_DISABLE'}
remaining_physical=[p for ref in ['U1','U2','R10','R11','R25','TP901','TP902','TP903'] for p in fps[ref].Pads() if (ref,p.GetNumber()) in remaining_expected]
assert len(remaining_physical)==13
assert {(p.GetParentFootprint().GetReference(),p.GetNumber()):p.GetNetname() for p in remaining_physical}==remaining_expected
# Complete physical coverage: repeated SH/EPAD numbers retain distinct UUIDs.
active_physical=[p for f in fps.values() for p in f.Pads() if p.GetNetname() and not p.GetNetname().startswith('unconnected-')]
all_net_pads=collections.defaultdict(list)
for p in active_physical:all_net_pads[p.GetNetname()].append(p)
complete_net_checks={}
for net,physical in sorted(all_net_pads.items()):
 root=(physical[0].GetParentFootprint().GetReference(),physical[0].GetNumber())
 _,seen=connected(root,with_uuids=True)
 assert all(p.m_Uuid.AsString() in seen for p in physical),('Disconnected physical pad',net)
 copper=[t for t in board.GetTracks() if t.GetNetname()==net]
 assert all(t.m_Uuid.AsString() in seen for t in copper),('Isolated track or via',net)
 complete_net_checks[net]={'root':list(root),'physical_pads':len(physical),'tracks_and_vias':len(copper),'status':'PASS'}
assert all(t.GetNetname() in complete_net_checks for t in board.GetTracks()),'Track belongs to a net without an active pad'
assert all(not p.IsOnLayer(k.F_Cu) and p.IsOnLayer(k.B_Cu) and not p.IsOnLayer(k.B_Paste) for ref in ['TP901','TP902','TP903'] for p in fps[ref].Pads())
usb_cc_expected={('J1','A5'):'CC1',('J1','B5'):'CC2',('R1','1'):'CC1',('R1','2'):'GND',('R2','1'):'CC2',('R2','2'):'GND'}
usb_cc_physical=[p for ref in ['J1','R1','R2'] for p in fps[ref].Pads() if ref!='J1' or p.GetNumber() in ['A5','B5']]
assert len(usb_cc_physical)==6
assert {(p.GetParentFootprint().GetReference(),p.GetNumber()):p.GetNetname() for p in usb_cc_physical}==usb_cc_expected
usb_cc_roots={'CC1':('J1','A5'),'CC2':('J1','B5'),'GND':('C8','2')}
usb_cc_uuids={net:connected(root,with_uuids=True)[1] for net,root in usb_cc_roots.items()}
assert all(p.m_Uuid.AsString() in usb_cc_uuids[p.GetNetname()] for p in usb_cc_physical),'USB CC physical contact is disconnected'
assert all(fps[ref].GetValue()=='5.1k 1%' for ref in ['R1','R2'])
battery_expected={('U1','7'):'BAT_ADC',('U1','22'):'BAT_SENSE_EN',('Q1','1'):'SENSE_GATE',('Q1','2'):'VBAT_PROTECTED',('Q1','3'):'VBAT_SENSE_SW',('Q2','1'):'BAT_SENSE_EN',('Q2','2'):'GND',('Q2','3'):'SENSE_GATE',('R26','1'):'VBAT_PROTECTED',('R26','2'):'SENSE_GATE',('R27','1'):'BAT_SENSE_EN',('R27','2'):'GND',('R28','1'):'VBAT_SENSE_SW',('R28','2'):'BAT_ADC',('R29','1'):'BAT_ADC',('R29','2'):'GND',('C18','1'):'BAT_ADC',('C18','2'):'GND'}
battery_physical=[p for ref in ['U1','Q1','Q2','R26','R27','R28','R29','C18'] for p in fps[ref].Pads() if ref!='U1' or p.GetNumber() in ['7','22']]
assert len(battery_physical)==18
battery_roots={'BAT_ADC':('U1','7'),'BAT_SENSE_EN':('U1','22'),'SENSE_GATE':('Q1','1'),'VBAT_SENSE_SW':('Q1','3'),'VBAT_PROTECTED':('J2','1'),'GND':('C8','2')}
battery_uuids={net:connected(root,with_uuids=True)[1] for net,root in battery_roots.items()}
assert {(p.GetParentFootprint().GetReference(),p.GetNumber()):p.GetNetname() for p in battery_physical}==battery_expected
assert all(p.m_Uuid.AsString() in battery_uuids[p.GetNetname()] for p in battery_physical),'Battery physical contact is disconnected'
button_channels=['PREV','NEXT','PLAY','VOL_DOWN','VOL_UP']
button_refs=[f'SW{i}' for i in range(3,8)]+[f'R{i}' for i in range(19,24)]+[f'C{i}' for i in range(13,18)]
button_physical=[p for ref in button_refs+['U1'] for p in fps[ref].Pads()
 if (ref!='U1' and p.GetNumber()) or (ref=='U1' and p.GetNumber() in ['11','12','13','14','15'])]
assert len(button_physical)==45
button_roots={checks['BUTTON_'+name]['net']:groups['BUTTON_'+name][0] for name in button_channels}
button_roots.update({'+3V3':('C7','1'),'GND':('C8','2')})
button_uuid_groups={net:connected(root,with_uuids=True)[1] for net,root in button_roots.items()}
assert all(p.m_Uuid.AsString() in button_uuid_groups[p.GetNetname()] for p in button_physical),'Button physical contact not connected to its tested root'
sd_refs=['J5','C11','C12','R12','R13','R14','R15','R16','R17','R18','R25']
sd_physical=[p for ref in sd_refs+['U1'] for p in fps[ref].Pads()
 if ref!='U1' or p.GetNumber() in ['9','30','31','32','34']]
assert len(sd_physical)==39
sd_expected={(p.GetParentFootprint().GetReference(),p.GetNumber()) for p in sd_physical}
assert sd_expected<={key for expected in groups.values() for key in expected}
sd_roots={checks[name]['net']:expected[0] for name,expected in groups.items() if name.startswith('SD_')}
sd_roots.update({'+3V3':('C7','1'),'GND':('C8','2')})
sd_uuid_groups={net:connected(root,with_uuids=True)[1] for net,root in sd_roots.items()}
assert all(p.m_Uuid.AsString() in sd_uuid_groups[p.GetNetname()] for p in sd_physical),'SD physical pad not connected to its tested root'
service_physical=[p for ref in ['U1','R8','R9','C10','J3'] for p in fps[ref].Pads()
 if ref!='U1' or p.GetNumber() in ['8','21','35','36']]
service_expected={(p.GetParentFootprint().GetReference(),p.GetNumber()) for p in service_physical}
assert len(service_expected)==16
assert service_expected<={key for expected in groups.values() for key in expected},'Incomplete service pad coverage'
module_physical=[p for p in fps['U1'].Pads() if p.GetNetname()=='GND']
assert len(module_physical)==29
_,ground_uuids=connected(('C8','2'),with_uuids=True)
assert all(p.m_Uuid.AsString() in ground_uuids for p in module_physical),'Not every physical module GND land reaches the common plane'
guard_refs={ref for ref in fps if re.fullmatch(r'[RCDUJ]90[0-9]',ref)}
guard_expected={(ref,p.GetNumber()) for ref in guard_refs for p in fps[ref].Pads()
 if p.GetNumber() and p.GetNetname() and not p.GetNetname().startswith('unconnected-')}
guard_covered={key for expected in groups.values() for key in expected if key[0] in guard_refs}
assert guard_expected==guard_covered,('Guard pin coverage',guard_expected-guard_covered,guard_covered-guard_expected)
all_zones=list(board.Zones());zones=[z for z in all_zones if not z.GetIsRuleArea()];assert len(zones)==1
rules=[z for z in all_zones if z.GetIsRuleArea()];assert len(rules)==1
rule=rules[0]
assert list(rule.GetLayerSet().Seq())==[k.F_Cu] and rule.GetDoNotAllowPads() and rule.GetDoNotAllowTracks() and rule.GetDoNotAllowVias() and rule.GetDoNotAllowZoneFills()
z=zones[0];assert list(z.GetLayerSet().Seq())==[k.In1_Cu] and z.GetNetname()=='GND' and z.IsFilled()
filled=z.GetFilledPolysList(k.In1_Cu);area=filled.Area()/1e12;assert area>1000
# Exact polygon intersection checks the nominal antenna rectangle, not a grid.
ant=k.SHAPE_POLY_SET();ant.NewOutline()
for x,y in [(5.6,1.4),(18.8,1.4),(18.8,6.8),(5.6,6.8)]:ant.Append(k.FromMM(x),k.FromMM(y))
intersection=k.SHAPE_POLY_SET(filled);intersection.BooleanIntersection(ant)
assert intersection.Area()==0,'Filled ground enters antenna keepout'
drc_path=OUT/'drc.json';drc=json.loads(drc_path.read_text())
assert drc['source']==pcb.name and drc_path.stat().st_mtime>=pcb.stat().st_mtime
errors=[v for v in drc['violations'] if v['severity']=='error']
assert not errors,[(v['type'],v['description']) for v in errors]
assert not drc['unconnected_items'],'Complete physical-copper check requires zero unrouted'
assert all(v['type']=='silk_edge_clearance' for v in drc['violations'])
layout=OUT/'packing-report.json';lp=json.loads(layout.read_text())
assert lp['board_sha256']==hashlib.sha256(pcb.read_bytes()).hexdigest()
audio_source=ROOT/'firmware/bluetooth/main/audio_source.c'
sd_clock_khz=int(re.search(r'host\.max_freq_khz\s*=\s*(\d+)',audio_source.read_text()).group(1))
assert sd_clock_khz==10000
paths=[audio_source,Path(__file__),ROOT/'scripts/pcb_power_layout.py',ROOT/'scripts/pcb_power_control.py',ROOT/'scripts/pcb_temperature_guard.py',ROOT/'scripts/pcb_module_ground.py',ROOT/'scripts/pcb_esp_service.py',ROOT/'scripts/pcb_sd_routes.py',ROOT/'scripts/pcb_ui_routes.py',ROOT/'scripts/pcb_button_next.py',ROOT/'scripts/pcb_button_play.py',ROOT/'scripts/pcb_button_volume.py',ROOT/'scripts/pcb_battery_sense.py',ROOT/'scripts/pcb_usb_cc.py',ROOT/'scripts/pcb_remaining_signals.py',ROOT/'scripts/build_pcb_placement_study.py',pcb,drc_path,layout]
report={'status':'ALL_NAMED_COPPER_CONNECTED_STUDY','design_ready':False,'hardware_tested':False,
 'scope':'All named non-NC physical copper pads, tracks and vias reach a per-net root; named local groups, filled ground/antenna intersection and current native DRC. Not schematic UUID parity, RF, thermal, mechanical, electrical simulation or production acceptance.',
 'battery_sense_physical_pads_checked':len(battery_physical),'battery_analog_accuracy_or_dynamic_acceptance':False,
 'battery_sense_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in battery_physical],
 'usb_cc_route_lengths_mm':{net:sum(math.dist(t['start_mm'],t['end_mm']) for t in lp['power_routing']['track_segments'] if t['net']==net) for net in ['CC1','CC2']},
 'usb_cc_physical_pads_checked':len(usb_cc_physical),'usb_cc_resistor_values':{ref:fps[ref].GetValue() for ref in ['R1','R2']},'usb_type_c_protocol_or_current_acceptance':False,
 'usb_cc_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in usb_cc_physical],
 'all_named_copper_connected':True,'complete_net_checks':complete_net_checks,'all_named_physical_pads_checked':len(active_physical),'all_tracks_and_vias_checked':len(list(board.GetTracks())),
 'explicit_nc_pads':[{'ref':f.GetReference(),'number':p.GetNumber(),'net':p.GetNetname()} for f in fps.values() for p in f.Pads() if p.GetNetname().startswith('unconnected-')],
 'remaining_signal_physical_pads_checked':len(remaining_physical),
 'remaining_signal_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in remaining_physical],
 'local_groups':checks,'in1_ground_area_mm2':area,'nominal_antenna_filled_copper_intersection_mm2':0,
 'led_active_pads_checked':5,'button_ground_physical_pads_checked':10,
 'button_signal_routes_complete':True,'button_channels_completed':button_channels,
 'all_button_physical_active_pads_checked':len(button_physical),
 'button_volume_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in button_physical
  if p.GetParentFootprint().GetReference() in ['SW6','SW7','R22','R23','C16','C17'] or (p.GetParentFootprint().GetReference()=='U1' and p.GetNumber() in ['11','12'])],
 'button_play_physical_active_pads_checked':9,
 'button_play_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]}
  for ref in ['U1','SW5','R21','C15'] for p in fps[ref].Pads()
  if (ref=='U1' and p.GetNumber()=='15') or (ref!='U1' and p.GetNumber())],
 'button_next_physical_active_pads_checked':9,
 'button_next_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]}
  for ref in ['U1','SW4','R20','C14'] for p in fps[ref].Pads()
  if (ref=='U1' and p.GetNumber()=='14') or (ref!='U1' and p.GetNumber())],
 'button_prev_physical_active_pads_checked':9,'button_filter_ground_pads_checked':5,
 'button_prev_and_filter_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]}
  for ref in ['U1','SW3','R19']+[f'C{i}' for i in range(13,18)] for p in fps[ref].Pads()
  if (ref=='U1' and p.GetNumber()=='13') or (ref in ['SW3','R19','C13'] and p.GetNumber()) or (ref in ['C14','C15','C16','C17'] and p.GetNumber()=='2')],
 'ui_physical_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]}
  for ref in ['U1','R24','D1']+[f'SW{i}' for i in range(3,8)] for p in fps[ref].Pads()
  if (ref=='U1' and p.GetNumber()=='33') or ref in ['R24','D1'] or (ref.startswith('SW') and p.GetNumber() in ['3','4'])],
 'sd_footprint_top_keepouts_xy_mm':[[[k.ToMM(z.Outline().COutline(0).CPoint(i).x),
  k.ToMM(z.Outline().COutline(0).CPoint(i).y)] for i in range(z.Outline().COutline(0).PointCount())]
  for z in fps['J5'].Zones() if z.GetDoNotAllowTracks()],
 'sd_physical_active_pads_checked':len(sd_physical),
 'sd_j5_physical_pads_checked':sum(p.GetParentFootprint().GetReference()=='J5' for p in sd_physical),
 'sd_physical_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in sd_physical],
 'sd_clock_firmware_khz':sd_clock_khz,'sd_signal_integrity_or_power_transient_acceptance':False,
 'esp_service_j3_pins_checked':sum(p.GetParentFootprint().GetReference()=='J3' for p in service_physical),
 'esp_service_active_pins_checked':len(service_expected),
 'esp_service_pads':[{'ref':p.GetParentFootprint().GetReference(),'number':p.GetNumber(),'net':p.GetNetname(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]]} for p in service_physical],
 'esp_service_scope':'J3 six bare service lands, R8/R9/C10 and U1 endpoints; not a jig design or firmware-download test',
 'module_physical_ground_pads_checked':len(module_physical),
 'module_physical_ground_pads':[{'number':p.GetNumber(),'uuid':p.m_Uuid.AsString(),
  'xy_mm':[k.ToMM(p.GetPosition().x),k.ToMM(p.GetPosition().y)],
  'bbox_mm':[k.ToMM(v) for v in [p.GetBoundingBox().GetLeft(),p.GetBoundingBox().GetTop(),
   p.GetBoundingBox().GetRight(),p.GetBoundingBox().GetBottom()]],
  'bbox_is_not_exact_custom_polygon':p.GetShape()==k.PAD_SHAPE_CUSTOM}
  for p in sorted(module_physical,key=lambda p:(int(p.GetNumber()),p.GetPosition().x,p.GetPosition().y))],
 'module_epad_physical_lands_checked':sum(p.GetNumber()=='55' for p in module_physical),
 'temperature_guard_active_pins_checked':len(guard_expected),'temperature_guard_references':sorted(guard_refs),
 'offboard_thermistor_not_on_pcb':True,'temperature_guard_dynamic_or_thermal_acceptance':False,
 'drc_errors':0,'drc_warnings':len(drc['violations']),
 'warning_types':dict(collections.Counter(v['type'] for v in drc['violations'])),
 'remaining_unconnected_items':len(drc['unconnected_items']),'default_ignored_rules':drc.get('ignored_checks',[]),
 'pad_center_distances_mm':lp['power_routing']['pad_center_distances_mm'],
 'limits':lp['power_routing']['limits']+['0.3mm FR4 strip remains under rear of nominal antenna; no RF equivalence or mechanical clearance proof',
 'C8/C9, R8/C10, R12/R13 and C18/R29 intentionally sit inside broad XY RF reservation behind feed; actual antenna copper keepout remains clear'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(OUT/'power-copper-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'groups':len(checks),'drc_errors':0,'drc_warnings':len(drc['violations']),
 'unconnected':report['remaining_unconnected_items'],'ground_area_mm2':area},indent=2))
