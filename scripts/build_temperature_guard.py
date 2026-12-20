"""Standalone review block; not yet connected to the Rev C charger CE.
Manufacturer pin numbers, local TLV6710/TPS3808 symbols, native KiCad fallback.
"""
from pathlib import Path
import json,csv,copy
from native_schematic import Sheet,native,form
from build_ti_guard_footprints import build as build_footprints
from sexp import child,children,dumps,Atom as A
r=Path(__file__).resolve().parents[1];out=r/'hardware/blocks/temperature_guard';out.mkdir(parents=True,exist_ok=True)
local=out/'libraries';local.mkdir(exist_ok=True)
def box(name,pins):
 s=form(f'(symbol "{name}" (in_bom yes) (on_board yes) (property "Reference" "U" (at 0 12.7 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 -12.7 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start -10.16 10.16) (end 10.16 -10.16) (stroke (width 0.254) (type default)) (fill (type background)))))')
 unit=[A('symbol'),name+'_1_1']
 for no,label,kind,x,y,angle in pins:
  unit.append(form(f'(pin {kind} line (at {x} {y} {angle}) (length 2.54) (name "{label}" (effects (font (size 1.0 1.0)))) (number "{no}" (effects (font (size 1.0 1.0)))))'))
 s.append(unit);return s
comp=box('TLV6710_DDC',[('1','OUTA','open_collector',12.7,5.08,180),('2','GND','power_in',0,-12.7,90),('3','INA','input',-12.7,5.08,0),('4','INB','input',-12.7,-5.08,0),('5','VDD','power_in',0,12.7,270),('6','OUTB','open_collector',12.7,-5.08,180)])
supervisor=box('TPS3808G25_DBV',[('1','~{RESET}','open_collector',12.7,5.08,180),('2','GND','power_in',0,-12.7,90),('3','~{MR}','input',-12.7,-5.08,0),('4','CT','passive',12.7,-5.08,180),('5','SENSE','input',-12.7,5.08,0),('6','VDD','power_in',0,12.7,270)])
inverter=native('74xGxx','74LVC1G06');inverter[1]='SN74LVC1G06_DBV'
for sub in children(inverter,'symbol'):sub[1]=sub[1].replace('74LVC1G06_',inverter[1]+'_')
unit=next(x for x in children(inverter,'symbol') if x[1].endswith('_1_1'))
unit.append(form('(pin no_connect line (at 12.7 -7.62 180) (length 2.54) (name "NC" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))'))
custom={s[1]:s for s in [comp,supervisor,inverter]}
buffer=native('74xGxx','74LVC1G17');buffer[1]='SN74LVC1G17_DBV'
for sub in children(buffer,'symbol'):sub[1]=sub[1].replace('74LVC1G17_',buffer[1]+'_')
custom[buffer[1]]=buffer
reference=native('Reference_Voltage','LM4040DBZ-2.5');reference[1]='LM4040_M3'
for sub in children(reference,'symbol'):sub[1]=sub[1].replace('LM4040DBZ-2.5_',reference[1]+'_')
custom[reference[1]]=reference
footprints={'TLV6710_DDC':'TI_DDC0006A','TPS3808G25_DBV':'TI_DBV0006A',
 'SN74LVC1G06_DBV':'TI_DBV0005A','SN74LVC1G17_DBV':'TI_DBV0005A','LM4040_M3':'TI_DBZ0003A'}
for name,fp in footprints.items():
 symbol=custom[name]
 filters=next((p for p in children(symbol,'property') if p[1]=='ki_fp_filters'),None)
 if filters:filters[2]=fp
 else:symbol.append(form(f'(property "ki_fp_filters" "{fp}" (at 0 0 0) (effects (font (size 1 1)) (hide yes)))'))
for name,source,filter_value in [('Remote_103JT','Thermistor_NTC',None),('NTC_WireLands','Conn_01x02','WirePads_1x02_P2mm_DRAFT')]:
 lib='Device' if name=='Remote_103JT' else 'Connector_Generic'
 symbol=native(lib,source);symbol[1]=name
 for sub in children(symbol,'symbol'):sub[1]=sub[1].replace(source+'_',name+'_')
 for prop in list(children(symbol,'property')):
  if prop[1]=='ki_fp_filters':
   if filter_value is None:symbol.remove(prop)
   else:prop[2]=filter_value
 custom[name]=symbol
s=Sheet('hyottoko-temperature-guard','guard','Independent charge temperature guard / REVIEW',custom)
child(s.sch,'generator')[1]='hyottoko-temperature-guard-generator';child(child(s.sch,'title_block'),'rev')[1]='TG-draft-01'
rf='Resistor_SMD:R_0603_1608Metric';cf='Capacitor_SMD:C_0603_1608Metric'
def resistor(ref,value,x,y,a,b):s.add(ref,'Device:R',value,x,y,{'1':a,'2':b},rf)
def capacitor(ref,x,y,net):s.add(ref,'Device:C','100n 16V X7R',x,y,{'1':net,'2':'GND'},cf)
resistor('R901','3.3k 1%',38.1,50.8,'VBUS','TEMP_REF')
s.add('D901','Hyottoko:LM4040_M3','LM4040AIM3-2.5/NOPB',101.6,50.8,{'1':'TEMP_REF','2':'GND'},'Hyottoko:TI_DBZ0003A',mpn='LM4040AIM3-2.5/NOPB',status='A-grade / industrial; manufacturer land example reviewed; physical assembly pending',datasheet='https://www.ti.com/lit/ds/symlink/lm4040-n.pdf')
resistor('R902','10k 1%',165.1,50.8,'TEMP_REF','GUARD_NTC')
s.add('TH901','Hyottoko:Remote_103JT','103JT-025 / remote sensor',254,50.8,{'1':'GUARD_NTC','2':'GND'},mpn='103JT-025',status='Off-board sensor; ChipDip qty1 offer verified; thermal attachment pending',datasheet='https://static.chipdip.ru/lib/836/DOC028836559.pdf')
# This is a harness termination, not a geometrical model of the film leads.
fpdir=local/'Hyottoko.pretty';fpdir.mkdir(exist_ok=True)
package_records=build_footprints(fpdir)
(fpdir/'WirePads_1x02_P2mm_DRAFT.kicad_mod').write_text('(footprint "WirePads_1x02_P2mm_DRAFT" (version 20260306) (generator "hyottoko-native-generator") (layer "F.Cu") (attr smd exclude_from_pos_files exclude_from_bom) (pad "1" smd rect (at 0 0) (size 1 2) (layers "F.Cu" "F.Mask")) (pad "2" smd rect (at 2 0) (size 1 2) (layers "F.Cu" "F.Mask")) (fp_rect (start -1 -1.5) (end 3 1.5) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd")))\n')
s.add('J902','Hyottoko:NTC_WireLands','NTC harness / wire lands',342.9,50.8,{'1':'GUARD_NTC','2':'GND'},'Hyottoko:WirePads_1x02_P2mm_DRAFT',in_bom=False,status='Non-fitted wire lands; assembly envelope and strain relief open')
resistor('R903','130k 1%',38.1,114.3,'GUARD_NTC','TEMP_HOT')
resistor('R904','100k 1%',88.9,114.3,'TEMP_HOT','GND')
resistor('R905','294k 1%',152.4,114.3,'GUARD_NTC','TEMP_COLD')
resistor('R906','100k 1%',203.2,114.3,'TEMP_COLD','GND')
s.add('U901','Hyottoko:TLV6710_DDC','TLV6710DDCR',292.1,114.3,{'1':'TEMP_WINDOW_OK','2':'GND','3':'TEMP_HOT','4':'TEMP_COLD','5':'VBUS','6':'TEMP_WINDOW_OK'},'Hyottoko:TI_DDC0006A',mpn='TLV6710DDCR',datasheet='https://www.ti.com/lit/ds/symlink/tlv6710.pdf')
resistor('R907','100k 1%',38.1,190.5,'VBUS','TEMP_WINDOW_OK')
s.add('U902','Hyottoko:TPS3808G25_DBV','TPS3808G25DBVR',114.3,190.5,{'1':'TEMP_READY','2':'GND','3':'TEMP_WINDOW_OK','4':None,'5':'TEMP_REF','6':'VBUS'},'Hyottoko:TI_DBV0006A',mpn='TPS3808G25DBVR',datasheet='https://www.ti.com/lit/ds/symlink/tps3808.pdf')
resistor('R908','47k 1%',190.5,190.5,'TEMP_REF','TEMP_READY')
s.add('U904','Hyottoko:SN74LVC1G17_DBV','SN74LVC1G17DBVR',241.3,190.5,{'1':None,'2':'TEMP_READY','3':'GND','4':'TEMP_READY_FAST','5':'TEMP_REF'},'Hyottoko:TI_DBV0005A',mpn='SN74LVC1G17DBVR',datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g17.pdf')
s.add('U903','Hyottoko:SN74LVC1G06_DBV','SN74LVC1G06DBVR',317.5,190.5,{'1':None,'2':'TEMP_READY_FAST','3':'GND','4':'CHG_DISABLE','5':'TEMP_REF'},'Hyottoko:TI_DBV0005A',mpn='SN74LVC1G06DBVR',datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g06.pdf')
resistor('R909','68k 1%',381,190.5,'VBUS','CHG_DISABLE')
for ref,x,net in [('C901',38.1,'TEMP_REF'),('C902',88.9,'VBUS'),('C903',139.7,'VBUS'),('C904',190.5,'TEMP_REF'),('C905',228.6,'TEMP_REF')]:capacitor(ref,x,246.38,net)
for ref,x,net in [('TP901',254,'VBUS'),('TP902',304.8,'GND'),('TP903',355.6,'CHG_DISABLE')]:s.add(ref,'Connector:TestPoint',net,x,246.38,{'1':net},'TestPoint:TestPoint_Pad_D1.0mm',in_bom=False)
for i,(x,net) in enumerate([(38.1,'VBUS'),(88.9,'GND'),(139.7,'TEMP_REF')]):s.add(f'#FLG90{i}','power:PWR_FLAG','PWR_FLAG',x,276.86,{'1':net},in_bom=False)
# Remote sensor is in the purchasing BOM but has no PCB placement.
for sym in children(s.sch,'symbol'):
 if any(p[1]=='Reference' and p[2]=='TH901' for p in children(sym,'property')):child(sym,'on_board')[1]=A('no')
 props={p[1]:p for p in children(sym,'property')}
 if props['Reference'][2]=='D901':
  for key,y in [('Reference',43.18),('Value',45.72)]:
   at=child(props[key],'at');at[1]=97.79;at[2]=y
 offers={p['mpn']:p for p in json.loads((r/'docs/research/sources/chipdip-temperature-guard.json').read_text())['offers']}
 if props['MPN'][2] in offers:
  offer=offers[props['MPN'][2]]
  qualification=f"ChipDip qty1 offer {offer['sku']} verified 2026-10-21; manufacturer land example reviewed; physical assembly/operation untested"
  props['Qualification'][2]=qualification
  next(p for p in s.parts if p['reference']==props['Reference'][2])['qualification']=qualification
 if props['Reference'][2] in ['U901','U902','U903','U904']:
  x,y=map(float,child(sym,'at')[1:3])
  for key,offset in [('Reference',-22.86),('Value',-20.32)]:
   at=child(props[key],'at');at[1]=x-10.16;at[2]=round(y+offset,4)
s.note('REVIEW ONLY: not connected to Rev C CE. No battery charging authorised by this block.\nNTC open/short must disable. TPS3808 monitors reference and MR, CT open = 20ms nominal release.\nU903 OPEN DRAIN is required; do not substitute a push-pull inverter. REF supplies logic only; CE pulls up to VBUS.',25.4,20.32)
s.note('Sensor is OFF BOARD. J902 is wire termination only. Do not trap the film against a printed panel.\nBQ24074 TS disposition, complete RT error, startup/ramp and thermal coupling need qualification.',25.4,91.44)
s.note('VBUS design range 4.35..5.5V. Exact TI qty1 offers verified; lands reviewed; assembly untested. No parts purchased.\nOnly reference/window logic analysed: no physical timing, sensor attachment or charger test.',25.4,152.4)
from selected_passives import apply_selected_passives
apply_selected_passives(s.parts, s.sch)
s.write(out/'hyottoko-temperature-guard.kicad_sch')
(out/'hyottoko-temperature-guard.kicad_pro').write_text(json.dumps(json.loads((r/'hardware/rev-c/hyottoko-bt-rev-c.kicad_pro').read_text()),indent=2)+'\n')
(out/'connectivity.json').write_text(json.dumps(s.parts,indent=2)+'\n')
with (out/'bom-draft.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=['reference','value','mpn','footprint','qualification']);w.writeheader()
 for p in s.parts:
  if p['in_bom']:w.writerow({k:p[k] for k in w.fieldnames})
(local/'Hyottoko.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),[A('version'),A('20251024')],[A('generator'),'hyottoko-native-generator'],*custom.values()])+'\n')
(out/'sym-lib-table').write_text('(sym_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.kicad_sym") (options "") (descr "Manufacturer pin maps / review")))\n')
(out/'fp-lib-table').write_text('(fp_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.pretty") (options "") (descr "Wire termination draft")))\n')
(out/'reports').mkdir(exist_ok=True)
(out/'reports/package-review.json').write_text(json.dumps({'manufacturer_lands_reviewed':True,'physical_assembly_tested':False,'design_ready':False,'packages':package_records,'scope':'Manufacturer land examples and local Z budget only; no complete enclosure/PCB placement or 3D model validation'},indent=2)+'\n')
print('Temperature guard standalone draft:',len(s.parts),'symbols; Rev C unchanged')
