"""Create Rev C from preserved Rev A; never overwrite the archival inputs.
Rev C remains an engineering draft. No PCB or battery qualification implied.
"""
from pathlib import Path
import json,shutil,sys,uuid,copy
from sexp import loads,dumps,children,child,Atom as A
from native_schematic import native
from selected_passives import apply_selected_passives
from status_led import build_footprint as build_led_footprint,NAME as LED_FP,DATASHEET as LED_DATASHEET
from battery_connection import selection as battery_connection_selection,write_assembly_bom
r=Path(__file__).resolve().parents[1];src=r/'hardware/rev-a';dst=r/'hardware/rev-c'
mechanical_offers={o['reference']:o for o in json.loads((r/'docs/research/sources/mechanical-controls-offers.json').read_text())['offers']}
battery_connection=battery_connection_selection()
dst.mkdir(exist_ok=True)
shutil.copytree(src/'libraries',dst/'libraries',dirs_exist_ok=True)
build_led_footprint(dst/'libraries/Hyottoko.pretty')
switch_fp='SW_CK_PCM12SMTR_DRAFT'
switch_pattern=loads(Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Button_Switch_SMD.pretty/SW_SPDT_PCM12.kicad_mod').read_text())
switch_pattern[1]=switch_fp
next(p for p in children(switch_pattern,'property') if p[1]=='Value')[2]='PCM12SMTR / REVIEW'
(dst/f'libraries/Hyottoko.pretty/{switch_fp}.kicad_mod').write_text(dumps(switch_pattern)+'\n')
for name in ['fp-lib-table','sym-lib-table']:
 shutil.copyfile(src/name,dst/name)
project=json.loads((src/'hyottoko-rev-a.kicad_pro').read_text())
(dst/'hyottoko-bt-rev-c.kicad_pro').write_text(json.dumps(project,indent=2)+'\n')
usb='USB_C_GCT_USB4500_16P_MidMount_DRAFT'
shutil.copyfile(r/f'hardware/blocks/usb/libraries/Hyottoko.pretty/{usb}.kicad_mod',dst/f'libraries/Hyottoko.pretty/{usb}.kicad_mod')
# Six non-fitted test lands; these are NOT a fitted connector or its clearance.
fp=[A('footprint'),'UART_Pogo_1x06_P2mm', [A('version'),A('20260306')],
 [A('generator'),'hyottoko-native-generator'],[A('layer'),'F.Cu'],
 [A('attr'),A('exclude_from_pos_files'),A('exclude_from_bom')]]
fp.append(loads('(fp_rect (start -0.75 -0.75) (end 10.75 0.75) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))'))
for i in range(6):
 fp.append(loads(f'(pad "{i+1}" smd {"rect" if i==0 else "circle"} (at {i*2} 0) (size 1 1) (layers "F.Cu" "F.Mask"))'))
(dst/'libraries/Hyottoko.pretty/UART_Pogo_1x06_P2mm.kicad_mod').write_text(dumps(fp)+'\n')
parts=json.loads((src/'connectivity.json').read_text())
for part in parts:
 if part['reference']=='SW1':part['pins']['1']='REG_EN_ON'
series=copy.deepcopy(next(p for p in parts if p['reference']=='R6'))
series.update(reference='R30',value='10k 1%',pins={'1':'VSYS','2':'REG_EN_ON'},
 qualification='Enable switch overlap current limiter; passive MPN qualification open')
parts.append(series)
ts_bias=copy.deepcopy(series)
ts_bias.update(reference='R31',value='10k 1%',pins={'1':'CHG_TS_BIAS','2':'GND'},
 qualification='IC TS bias only; remote TH901 + independent guard control battery temperature; physical qualification open')
parts.append(ts_bias)
for ref, template_ref in [('C19','C4'), ('C20','C2')]:
 capacitor=copy.deepcopy(next(p for p in parts if p['reference']==template_ref))
 capacitor.update(reference=ref,value='10u 10V X5R',qualification='Parallel local bulk for DC bias margin; startup/layout qualification open')
 parts.append(capacitor)
for capacitor in parts:
 if capacitor['reference'] in ['C2','C3']:capacitor['value']='10u 10V X5R'
for part in parts:
 if part['reference']=='R3':part['value']='8.66k 1%'
 if part['reference']=='C1':part.update(value='4.7u 25V X7R',footprint='Capacitor_SMD:C_0805_2012Metric')
 if part['reference']=='C10':part['value']='1u 16V X7R'
 if part['reference'] in ['C13','C14','C15','C16','C17']:part['value']='10n 50V X7R'
for p in parts:
 if p['reference']=='D1':
  p.update(value='KP-1608SURC / RED',mpn='KP-1608SURC',footprint='Hyottoko:'+LED_FP,
   qualification='ChipDip 952352225 qty1 30RUB Moscow stock checked 2026-10-22; Kingbright functional K=pad1; low-current visibility/optics/lot polarity and assembly unqualified')
 if p['reference']=='SW1':
  offer=mechanical_offers['SW1']
  p.update(value='POWER / PCM12SMTR',mpn=offer['mpn'],footprint='Hyottoko:'+switch_fp,
   qualification='Zener qty1 232RUB 4-6weeks checked 2026-10-21; native footprint versus C&K 2022 drawing reviewed; low-current/actuator/assembly untested')
 if p['reference']=='U2':
  p['pins']['1']='CHG_TS_BIAS';p['pins']['4']='CHG_DISABLE'
  p['qualification']='Independent temperature guard controls CE; TS bias R31 is not a sensor. Startup, timing and thermal coupling untested'
 if p['reference']=='J2':
  p.update(value='BATT INPUT / JST ACH',mpn=battery_connection['header_mpn'],footprint=battery_connection['footprint'],
   library_id='Hyottoko:Battery_JST_ACH_2Pin',pins={'1':'VBAT_PROTECTED','2':'GND'},
   qualification='ChipDip 8075654448 qty1 240RUB checked 2026-10-22; JST ACH 1.4mm nominal mated; protected pack BT1 and harness geometry/OD/crimp unqualified')
 if p['reference']=='J1':
  p.update(value='USB-C / USB4500-03-0-A',mpn=mechanical_offers['J1']['mpn'],footprint='Hyottoko:'+usb,
   library_id='Hyottoko:USB_C_GCT_USB4500',qualification='Zener qty1 1409RUB 4-6weeks checked 2026-10-21; DRAFT footprint; cutout, current drawing correlation and assembly open')
 if p['reference']=='J3':p['footprint']='Hyottoko:UART_Pogo_1x06_P2mm';p['library_id']='Hyottoko:UART_Pogo_6';p['qualification']='Non-fitted 3.3V UART test lands; jig and placement open'
local_symbols=[]
battery_symbol=native('Connector_Generic','Conn_01x02')
battery_symbol[1]='Hyottoko:Battery_JST_ACH_2Pin'
for sub in children(battery_symbol,'symbol'):sub[1]=sub[1].replace('Conn_01x02_','Battery_JST_ACH_2Pin_')
for prop in children(battery_symbol,'property'):
 if prop[1]=='Value':prop[2]='Battery_JST_ACH_2Pin'
 if prop[1]=='Footprint':prop[2]=battery_connection['footprint']
 if prop[1]=='Datasheet':prop[2]='https://www.jst-mfg.com/product/pdf/eng/eACH.pdf'
 if prop[1]=='ki_fp_filters':prop[2]='Connector_JST:JST_ACH_BM02B*'
local_symbols.append(battery_symbol)
# Four physical terminals: 1--2 are permanently common, as are 3--4.
# Stack each common pair on one schematic endpoint; retain all pad numbers.
button_name='PTS841_GKP'
button_fp='SW_CK_PTS841_GKP_DRAFT'
switch_library=loads(Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/Switch.kicad_sym').read_text())
button=copy.deepcopy(next(s for s in children(switch_library,'symbol') if s[1]=='SW_Push'))
button[1]='Hyottoko:'+button_name
for sub in children(button,'symbol'):
 sub[1]=sub[1].replace('SW_Push_',button_name+'_')
 pins=children(sub,'pin')
 if pins:
  left,right=pins
  child(right,'number')[1]='3';child(right,'name')[1]='3'
  for original,number in [(left,'2'),(right,'4')]:
   extra=copy.deepcopy(original);child(extra,'number')[1]=number;child(extra,'name')[1]=number;sub.append(extra)
for prop in children(button,'property'):
 if prop[1]=='Footprint':prop[2]='Hyottoko:'+button_fp
 if prop[1]=='Datasheet':prop[2]='https://www.ckswitches.com/media/2805/pts841.pdf'
 if prop[1]=='Description':prop[2]='PTS841 GKP: NO; internal pairs 1-2 and 3-4; pegs, no ESD terminal'
button.append(loads(f'(property "ki_fp_filters" "{button_fp}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))'))
local_button=copy.deepcopy(button);local_button[1]=button_name;local_symbols.append(local_button)
fp=loads(f'''(footprint "{button_fp}" (version 20260306)
 (generator "hyottoko-native-generator") (layer "F.Cu") (attr smd)
 (descr "PTS841 GKP; manufacturer land drawing. DRAFT: actuator/enclosure and current drawing image review pending")
 (fp_rect (start -4 -3) (end 4 3) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
 (fp_text user "PTS841 GKP / DRAFT" (at 0 2.2) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08)))))''')
for number,x,y in [('1',-2,-0.75),('2',2,-0.75),('3',2,0.75),('4',-2,0.75)]:
 fp.append(loads(f'(pad "{number}" smd rect (at {x} {y}) (size 1.2 0.9) (layers "F.Cu" "F.Paste" "F.Mask"))'))
for y in [-0.9,0.9]:
 fp.append(loads(f'(pad "" np_thru_hole circle (at 0 {y}) (size 0.8 0.8) (drill 0.8) (layers "*.Cu" "*.Mask"))'))
(dst/f'libraries/Hyottoko.pretty/{button_fp}.kicad_mod').write_text(dumps(fp)+'\n')
for part in parts:
 if part['reference'] in ['SW3','SW4','SW5','SW6','SW7']:
  signal=part['pins']['1']
  part.update(library_id='Hyottoko:'+button_name,mpn='PTS841 GKP SMTR LFS',
   footprint='Hyottoko:'+button_fp,value=part['value'].replace(' / MPN OPEN',' / PTS841 GKP'),
   qualification='CANDIDATE: ChipDip qty1 supplier order; land/pairs reviewed; actuator, low-current operation and mechanics open',
   pins={'1':signal,'2':signal,'3':'GND','4':'GND'})
for name in ['hyottoko-rev-a','power','controller','storage_controls']:
 tree=loads((src/(name+'.kicad_sch')).read_text())
 def walk(node):
  if not isinstance(node,list):return
  if node and node[0]=='uuid':node[1]=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/'+node[1]));return
  for i,x in enumerate(node):
   if isinstance(x,list):walk(x)
   elif isinstance(x,str) and not isinstance(x,A):
    x=x.replace('hyottoko-rev-a','hyottoko-bt-rev-c').replace('A-draft-01','C-draft-01').replace('REV A - DRAFT 01','REV C - BLUETOOTH DRAFT 01')
    # Path strings contain embedded UUIDs; remap each slash-delimited token.
    if node and node[0]=='path' and i==1 and x.startswith('/'):
     x='/'.join(str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/'+s)) if len(s)==36 else s for s in x.split('/'))
    node[i]=x
 walk(tree)
 if name=='power':
  def mapped_source_uid(key):
   original=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-a/'+key))
   return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/'+original))
  label=next(n for n in children(tree,'global_label') if child(n,'uuid')[1]==mapped_source_uid('SW1/label/1'))
  label[1]='REG_EN_ON'
  for key,net in [('U2/label/1','CHG_TS_BIAS'),('U2/label/4','CHG_DISABLE'),('J2/label/2','GND')]:
   next(n for n in children(tree,'global_label') if child(n,'uuid')[1]==mapped_source_uid(key))[1]=net
  removed={mapped_source_uid('J2/wire/3'),mapped_source_uid('J2/label/3')}
  tree[:]=[n for n in tree if not(isinstance(n,list) and child(n,'uuid') and child(n,'uuid')[1] in removed)]
  # Copy the real resistor geometry and its two net stubs, at an unused location.
  template=next(s for s in children(tree,'symbol') if any(p[1]=='Reference' and p[2]=='R6' for p in children(s,'property')))
  nodes=[template]
  for kind in ['wire','label']:
   for pin in ['1','2']:
    nodes.append(next(n for n in tree if isinstance(n,list) and child(n,'uuid') and child(n,'uuid')[1]==mapped_source_uid(f'R6/{kind}/{pin}')))
  def relocate(node,added,dx,dy):
   if not isinstance(node,list):return
   if node and node[0] in ['at','xy']:
    node[1]=round(float(node[1])+dx,4);node[2]=round(float(node[2])+dy,4)
   if node and node[0]=='uuid':node[1]=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/'+added['reference']+'/'+node[1]))
   if node and node[0]=='reference':node[1]=added['reference']
   if node and node[0]=='property':
    if node[1]=='Reference':node[2]=added['reference']
    if node[1]=='Value':node[2]=added['value']
    if node[1]=='Qualification':node[2]=added['qualification']
   for item in node:
    if isinstance(item,list):relocate(item,added,dx,dy)
  for added,dx,dy in [(series,-38.1,-35.56),(ts_bias,252.73,-55.88)]:
   for original in nodes:
    new=copy.deepcopy(original);relocate(new,added,dx,dy)
    if new[0]=='global_label':
     pin='1' if child(original,'uuid')[1]==mapped_source_uid('R6/label/1') else '2'
     new[1]=added['pins'][pin]
    tree.append(new)
  for ref,template_ref,dx,dy in [('C19','C4',-35.56,0),('C20','C2',0,31.75)]:
   template=next(s for s in children(tree,'symbol') if any(p[1]=='Reference' and p[2]==template_ref for p in children(s,'property')))
   added=next(p for p in parts if p['reference']==ref)
   nodes=[template]
   for kind in ['wire','label']:
    for pin in ['1','2']:
     nodes.append(next(n for n in tree if isinstance(n,list) and child(n,'uuid') and child(n,'uuid')[1]==mapped_source_uid(f'{template_ref}/{kind}/{pin}')))
   for original in nodes:
    new=copy.deepcopy(original);relocate(new,added,dx,dy);tree.append(new)
 for symbol in children(tree,'symbol'):
  props={p[1]:p for p in children(symbol,'property')}
  ref=props['Reference'][2]
  if ref=='D1':
   part=next(p for p in parts if p['reference']==ref)
   for key in ['Value','MPN','Footprint','Qualification']:props[key][2]=part[key.lower()]
   props['Datasheet'][2]=LED_DATASHEET
   child(props['Reference'],'at')[2]=float(child(symbol,'at')[2])-3.81
   child(props['Value'],'at')[2]=float(child(symbol,'at')[2])+6.35
  if ref=='SW1':
   part=next(p for p in parts if p['reference']==ref)
   for key in ['Value','MPN','Footprint','Qualification']:props[key][2]=part[key.lower()]
   props['Datasheet'][2]='https://static.chipdip.ru/lib/278/DOC034278640.pdf'
  if ref in ['R3','C1','C10','C13','C14','C15','C16','C17']:
   part=next(p for p in parts if p['reference']==ref)
   props['Value'][2]=part['value'];props['Footprint'][2]=part['footprint']
  if ref in ['C2','C3']:props['Value'][2]='10u 10V X5R'
  if ref=='U2':props['Qualification'][2]=next(p['qualification'] for p in parts if p['reference']==ref)
  if ref=='J2':
   part=next(p for p in parts if p['reference']==ref)
   for key in ['Value','MPN','Footprint','Qualification']:props[key][2]=part[key.lower()]
   props['Datasheet'][2]='https://www.jst-mfg.com/product/pdf/eng/eACH.pdf'
   child(symbol,'lib_id')[1]=part['library_id']
   # Generic 3-pin and 2-pin symbols use different vertical anchors.
   # Preserve the existing pin-1/pin-2 wire endpoints after changing symbol.
   child(symbol,'at')[2]=round(float(child(symbol,'at')[2])-2.54,4)
   for prop in children(symbol,'property'):
    child(prop,'at')[2]=round(float(child(prop,'at')[2])-2.54,4)
   if not any(s[1]==part['library_id'] for s in children(child(tree,'lib_symbols'),'symbol')):
    child(tree,'lib_symbols').append(copy.deepcopy(battery_symbol))
   props['Value'][2]=part['value'];props['Qualification'][2]=part['qualification']
   for pin in list(children(symbol,'pin')):
    if pin[1]=='3':symbol.remove(pin)
  if ref in ['SW3','SW4','SW5','SW6','SW7']:
   part=next(p for p in parts if p['reference']==ref)
   if not any(s[1]==button[1] for s in children(child(tree,'lib_symbols'),'symbol')):
    child(tree,'lib_symbols').append(copy.deepcopy(button))
   child(symbol,'lib_id')[1]=part['library_id']
   for key in ['Value','MPN','Footprint','Qualification']:
    props[key][2]=part[key.lower()]
   props['Datasheet'][2]='https://www.ckswitches.com/media/2805/pts841.pdf'
   for pin in list(children(symbol,'pin')):symbol.remove(pin)
   for pin in ['1','2','3','4']:
    symbol.append(loads(f'(pin "{pin}" (uuid "{uuid.uuid5(uuid.NAMESPACE_URL,"hyottoko/rev-c/"+ref+"/physical-pin/"+pin)}"))'))
  if ref in ['J1','J3']:
   part=next(p for p in parts if p['reference']==ref)
   for key in ['Value','MPN','Footprint','Qualification']:props[key][2]=part[key.lower()]
   old_id=child(symbol,'lib_id')[1];new_id=part['library_id']
   lib_symbols=child(tree,'lib_symbols')
   old=next(s for s in children(lib_symbols,'symbol') if s[1]==old_id)
   custom=copy.deepcopy(old);custom[1]=new_id
   old_name=old_id.split(':')[1];new_name=new_id.split(':')[1]
   for sub in children(custom,'symbol'):sub[1]=sub[1].replace(old_name+'_',new_name+'_')
   for prop in children(custom,'property'):
    if prop[1]=='ki_fp_filters':prop[2]=part['footprint'].split(':')[1]
    if prop[1]=='Footprint':prop[2]=part['footprint']
   lib_symbols.append(custom);child(symbol,'lib_id')[1]=new_id
   local=copy.deepcopy(custom);local[1]=new_name;local_symbols.append(local)
   if ref=='J3':child(symbol,'in_bom')[1]=A('no')
 if name=='hyottoko-rev-a':
  for text in children(tree,'text'):
   if 'FIRST PROTOTYPE' in text[1]:text[1]+='\nUSER: fully closed FDM enclosure; NO JACK. ChipDip procurement first.\nThis revision reuses Rev A circuits; USB/battery/power/RF qualification pending.'
 if name=='power':
  for note in children(tree,'text'):
   note[1]=note[1].replace('R_ISET 8.87k: ~100 mA', 'R_ISET 8.66k: ~103 mA nominal')
   if 'DRAFT: USB protection and battery protection architecture' in note[1]:
    position=child(note,'at');position[1]=280;position[2]=205
   note[1]=note[1].replace('BAT_NTC requires the selected pack sensor; never substitute a fixed resistor.',
    'R31 biases IC TS only. Remote TH901 and independent hardware guard control cell temperature.')
  tree.append(loads('(text "INDEPENDENT THERMAL GUARD: CHG_DISABLE drives BQ24074 CE. R31 only biases native TS.\\nJ2 JST ACH: pin 1 protected BT1 positive / red; pin 2 GND / black. BT1 pack MPN remains OPEN.\\nUse qualified AWG28 leads/contacts; TH901 is independent. NOT FOR CHARGING." (at 26 260 0) (effects (font (size 1.2 1.2)) (justify left)) (uuid "'+str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/thermal-release-gate'))+'"))'))
 filename='hyottoko-bt-rev-c' if name=='hyottoko-rev-a' else name
 if name=='storage_controls':
  tree.append(loads('(text "D1: KiCad pad 1 = cathode / GND, pad 2 = anode.\\nOrient by cathode mark; old datasheet endpoint numbers differ.\\nSub-mA visibility and printed optical path remain unqualified." (at 150 233 0) (effects (font (size 1.2 1.2)) (justify left)) (uuid "'+str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/status-led-polarity-note'))+'"))'))
 apply_selected_passives(parts, tree)
 (dst/(filename+'.kicad_sch')).write_text(dumps(tree)+'\n')
# Bring the independently checked guard into the hierarchy. The main-sheet
# input power flags already exist; keep only the guard TEMP_REF power flag.
guard_dir=r/'hardware/blocks/temperature_guard'
guard=loads((guard_dir/'hyottoko-temperature-guard.kicad_sch').read_text())
def guard_source_uid(key):
 return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/hyottoko-temperature-guard/guard/'+key))
remove_ids=set()
for ref in ['#FLG900','#FLG901']:
 remove_ids.update(guard_source_uid(ref+suffix) for suffix in ['', 'wire1','label1'])
guard[:]=[n for n in guard if not(isinstance(n,list) and (n[0]=='sheet_instances' or (child(n,'uuid') and child(n,'uuid')[1] in remove_ids)))]
root=loads((dst/'hyottoko-bt-rev-c.kicad_sch').read_text());root_uuid=child(root,'uuid')[1]
guard_uuid=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/guard/'+child(guard,'uuid')[1]))
def rehome(node):
 if not isinstance(node,list):return
 if node and node[0]=='uuid':node[1]=str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-c/guard/'+node[1]));return
 if node and node[0]=='project':node[1]='hyottoko-bt-rev-c'
 if node and node[0]=='path':node[1]='/'+root_uuid+'/'+guard_uuid
 for item in node:
  if isinstance(item,list):rehome(item)
rehome(guard)
for note in children(guard,'text'):
 note[1]=note[1].replace('REVIEW ONLY: not connected to Rev C CE. No battery charging authorised by this block.',
  'INTEGRATED REVIEW: CHG_DISABLE controls BQ24074 CE. Physical charge/startup tests not performed.')
 note[1]=note[1].replace('BQ24074 TS disposition, complete RT error, startup/ramp and thermal coupling need qualification.',
  'BQ24074 TS has nominal bias R31; GUARD_NTC is independent. RT error, startup and thermal coupling need qualification.')
 note[1]=note[1].replace('All ICs unpurchased; exact package/sourcing review pending.',
  'Exact ChipDip qty1 offers documented; package/assembly review pending. No parts purchased.')
guard_parts=json.loads((guard_dir/'connectivity.json').read_text())
guard_symbols={next(p[2] for p in children(s,'property') if p[1]=='Reference'):s for s in children(guard,'symbol')}
offers={p['mpn']:p for p in json.loads((r/'docs/research/sources/chipdip-temperature-guard.json').read_text())['offers']}
for part in guard_parts:
 ref=part['reference']
 if ref not in guard_symbols:continue
 symbol=guard_symbols[ref]
 part.update(sheet='temperature_guard',library_id=child(symbol,'lib_id')[1],on_board=child(symbol,'on_board')[1]=='yes')
 if part['mpn'] in offers:
  offer=offers[part['mpn']]
  part['qualification']=f"ChipDip qty1 offer {offer['sku']} verified 2026-10-21; package/assembly and physical operation untested"
  next(p for p in children(symbol,'property') if p[1]=='Qualification')[2]=part['qualification']
 parts.append(part)
(dst/'temperature_guard.kicad_sch').write_text(dumps(guard)+'\n')
root.append(loads(f'(sheet (at 35.56 113.03) (size 99.06 22.86) (stroke (width 0) (type default)) (fill (color 0 0 0 0)) (uuid "{guard_uuid}") (property "Sheetname" "Independent temperature guard" (at 35.56 110.49 0) (effects (font (size 1.27 1.27)) (justify left))) (property "Sheetfile" "temperature_guard.kicad_sch" (at 35.56 138.43 0) (effects (font (size 1.27 1.27)) (justify left))) (instances (project "hyottoko-bt-rev-c" (path "/{root_uuid}" (page "5")))))'))
(dst/'hyottoko-bt-rev-c.kicad_sch').write_text(dumps(root)+'\n')
shutil.copytree(guard_dir/'libraries/Hyottoko.pretty',dst/'libraries/Hyottoko.pretty',dirs_exist_ok=True)
local_symbols.extend(copy.deepcopy(children(loads((guard_dir/'libraries/Hyottoko.kicad_sym').read_text()),'symbol')))
(dst/'connectivity.json').write_text(json.dumps(parts,indent=2,ensure_ascii=False)+'\n')
local_file=dst/'libraries/Hyottoko.kicad_sym'
local_library=loads(local_file.read_text());local_library.extend(local_symbols)
local_file.write_text(dumps(local_library)+'\n')
import csv
with (dst/'bom-draft.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=['reference','value','mpn','footprint','sheet','qualification']);w.writeheader()
 for p in parts:
  if not p['reference'].startswith('#') and p['reference']!='J3' and p.get('in_bom',True):w.writerow({k:p[k] for k in w.fieldnames})
write_assembly_bom()
(dst/'reports').mkdir(exist_ok=True)
print('Rev C Bluetooth draft:',len(parts),'symbols, no codec/jack, battery unresolved')
