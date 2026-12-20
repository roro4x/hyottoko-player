"""Check exported KiCad netlist against the intended pin-to-net contract.
Does not claim schematic correctness; checks exact netlist export and selected invariants.
"""
from pathlib import Path
import json,sys,argparse
from sexp import loads,child,children
from schematic_connections import labelled_pins
parser=argparse.ArgumentParser();parser.add_argument('--revision',choices=['rev-a','rev-c'],default='rev-a')
revision=parser.parse_args().revision
ROOT=Path(__file__).resolve().parents[1];H=ROOT/'hardware'/revision
base='hyottoko-rev-a' if revision=='rev-a' else 'hyottoko-bt-rev-c'
intent=json.loads((H/'connectivity.json').read_text());netlist=loads((H/'reports'/(base+'.net')).read_text())
actual={}
for n in children(child(netlist,'nets'),'net'):
 name=child(n,'name')[1]
 for node in children(n,'node'):
  key=(child(node,'ref')[1],child(node,'pin')[1]);actual[key]=name
offboard_checks=0
for p in intent:
 if p.get('on_board') is False and not p['reference'].startswith('#'):
  schematic=loads((H/(p['sheet']+'.kicad_sch')).read_text())
  for pin,net in labelled_pins(schematic,p['reference']).items():
   actual[p['reference'],pin]=net;offboard_checks+=1
checks=0;errors=[]
for p in intent:
 if p['reference'].startswith('#'):continue
 for pin,net in p['pins'].items():
  if net is not None:
   checks+=1
   got=actual.get((p['reference'],pin))
   if got!=net:errors.append(f"{p['reference']}.{pin}: expected {net}, got {got}")
# Independently state critical expected connections; this catches accidental contract edits.
critical={('U1','3'):'+3V3',('U1','8'):'ESP_EN',('U1','21'):'ESP_BOOT_N',('U1','22'):'BAT_SENSE_EN',('U1','7'):'BAT_ADC',('U1','30'):'SD_SCK_MCU',('U1','31'):'SD_MOSI_MCU',('U1','32'):'SD_MISO',('U1','34'):'SD_CS',('U2','13'):'VBUS',('U2','2'):'VBAT_PROTECTED',('U2','10'):'VSYS',('U3','5'):'VSYS',('U3','1'):'+3V3',('U3','10'):'+3V3',('U3','3'):'GND',('U3','9'):'GND',('J5','9'):'SD_DETECT_N',('J5','10'):'GND',('Q1','2'):'VBAT_PROTECTED',('Q1','3'):'VBAT_SENSE_SW',('Q2','2'):'GND'}
button_land_checks=None
if revision=='rev-c':
 critical.update({('D1','1'):'GND',('D1','2'):'LED_ANODE',('R24','1'):'LED_STATUS',('R24','2'):'LED_ANODE'})
 for ref,net in [('C2','VBAT_PROTECTED'),('C3','VSYS'),('C4','VSYS'),('C19','VSYS'),('C20','VBAT_PROTECTED')]:
  critical.update({(ref,'1'):net,(ref,'2'):'GND'})
 critical.update({('U2','1'):'CHG_TS_BIAS',('U2','4'):'CHG_DISABLE',('R31','1'):'CHG_TS_BIAS',('R31','2'):'GND',
  ('J2','1'):'VBAT_PROTECTED',('J2','2'):'GND',('U903','4'):'CHG_DISABLE',('R909','1'):'VBUS',('R909','2'):'CHG_DISABLE',
  ('TH901','1'):'GUARD_NTC',('TH901','2'):'GND',('J902','1'):'GUARD_NTC',('J902','2'):'GND',
  ('U901','3'):'TEMP_HOT',('U901','4'):'TEMP_COLD',('U902','3'):'TEMP_WINDOW_OK',('U902','5'):'TEMP_REF'})
 critical.update({('SW1','1'):'REG_EN_ON',('SW1','2'):'REG_EN',('SW1','3'):'GND',
  ('R30','1'):'VSYS',('R30','2'):'REG_EN_ON',('R6','1'):'REG_EN',('R6','2'):'GND',('U3','6'):'REG_EN'})
 for ref,net in [('SW3','KEY_PREV_N'),('SW4','KEY_NEXT_N'),('SW5','KEY_PLAY_N'),('SW6','KEY_VOL_DOWN_N'),('SW7','KEY_VOL_UP_N')]:
  critical.update({(ref,'1'):net,(ref,'2'):net,(ref,'3'):'GND',(ref,'4'):'GND'})
 # Independent transcription of the reviewed manufacturer land drawing, mm.
 button=loads((H/'libraries/Hyottoko.pretty/SW_CK_PTS841_GKP_DRAFT.kicad_mod').read_text())
 pads=children(button,'pad');lands={p[1]:p for p in pads if p[1]}
 expected={'1':(-2,-0.75),'2':(2,-0.75),'3':(2,0.75),'4':(-2,0.75)}
 if set(lands)!=set(expected):errors.append('PTS841 physical terminal set mismatch')
 for no,(x,y) in expected.items():
  p=lands.get(no)
  if p is None:continue
  if [float(v) for v in child(p,'at')[1:3]]!=[x,y] or [float(v) for v in child(p,'size')[1:3]]!=[1.2,0.9]:
   errors.append(f'PTS841 land {no} geometry mismatch')
 holes=[p for p in pads if not p[1]]
 if len(holes)!=2 or sorted(tuple(float(v) for v in child(p,'at')[1:3]) for p in holes)!=[(0,-0.9),(0,0.9)]:
  errors.append('PTS841 locating hole positions mismatch')
 for p in holes:
  if p[2]!='np_thru_hole' or float(child(p,'drill')[1])!=0.8:errors.append('PTS841 locating hole type/diameter mismatch')
 button_land_checks={'numbered_pads':len(lands),'npth_holes':len(holes),'mechanical_qualification':False}
for key,want in critical.items():
 if actual.get(key)!=want:errors.append(f'Critical {key}: {actual.get(key)} != {want}')
# Card socket physical pads must all have an intentional symbol pin; no virtual switch.
fp=loads(Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Connector_Card.pretty/microSD_HC_Hirose_DM3D-SF.kicad_mod').read_text())
physical={p[1] for p in children(fp,'pad') if p[1]}
symbol=set(next(p for p in intent if p['reference']=='J5')['pins'])
if physical!=symbol:errors.append(f'SD pad mismatch: {physical ^ symbol}')
# User buttons must not use strapping pins 0/2/5/12/15.
strap_pads={'21','20','29','17','19'}
u1=next(p for p in intent if p['reference']=='U1')
if any(u1['pins'][p] and u1['pins'][p].startswith('KEY_') for p in strap_pads):errors.append('User key on boot strap')
erc=json.loads((H/'reports/erc.json').read_text());violations=[v for s in erc['sheets'] for v in s['violations']]
erc_errors=[v for v in violations if v.get('severity')=='error']
if erc_errors:errors.append(f'ERC has {len(erc_errors)} errors')
if erc.get('ignored_checks'):errors.append('ERC rules are ignored')
report={'intended_connected_pins_checked':checks,'critical_pin_checks':len(critical),'sd_symbol_matches_footprint':physical==symbol,'erc_violations':len(violations),'erc_errors':len(erc_errors),'erc_warnings':len(violations)-len(erc_errors),'ignored_erc_rules':erc.get('ignored_checks',[]),'design_ready':False,'open_erc_issues':[{'type':v['type'],'description':v['description']} for v in violations],'errors':errors,'scope':'Connectivity and selected pin invariants only; not a design release or electrical simulation.'}
if button_land_checks:report['pts841_land_checks']=button_land_checks
report['offboard_pins_checked_from_schematic']=offboard_checks
(H/'reports/connectivity-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));sys.exit(bool(errors))
