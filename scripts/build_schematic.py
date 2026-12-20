"""Generate the review draft from real KiCad symbols; never invent part UUIDs.
This is native KiCad file generation, independent of the unavailable Copilot catalogue.
"""
from pathlib import Path
import copy,uuid,json,csv
from sexp import Atom as A,loads,dumps,child,children
R=Path(__file__).resolve().parents[1]; OUT=R/'hardware/rev-a'
K=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')
LIB=R/'tools/espressif-kicad/symbols/Espressif.kicad_sym'
def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-a/'+s))
def form(s): return loads(s)
def effects(size=1): return form(f'(effects (font (size {size} {size})))')
cache={}
def library(lib):
 if lib not in cache:
  f=LIB if lib=='Espressif' else K/(lib+'.kicad_sym')
  cache[lib]={s[1]:s for s in children(loads(f.read_text()),'symbol')}
 return cache[lib]
def get_symbol(lib,name):
 s=copy.deepcopy(library(lib)[name]); base=child(s,'extends')
 if base:
  par=get_symbol(lib,base[1]); props={x[1]:x for x in children(s,'property')}
  par[1]=name
  for x in children(par,'symbol'): x[1]=x[1].replace(base[1]+'_',name+'_')
  par=[x for x in par if not(isinstance(x,list) and x and x[0]=='property' and x[1] in props)]
  par.extend(props.values());s=par
 return s
# Local symbol derived from KiCad Micro_SD_Card, with footprint-exact detector pads.
sd=get_symbol('Connector','Micro_SD_Card');sd[1]='DM3D_SF'
for sub in children(sd,'symbol'): sub[1]=sub[1].replace('Micro_SD_Card_','DM3D_SF_')
unit=next(x for x in children(sd,'symbol') if x[1].endswith('_1_1'))
for no,pn,yy in [('9','CD_A',-20.32),('10','CD_B',-22.86)]:
 unit.append(form(f'(pin passive line (at -22.86 {yy} 0) (length 5.08) (name "{pn}" (effects (font (size 1.27 1.27)))) (number "{no}" (effects (font (size 1.27 1.27)))))'))
cache['Hyottoko']={'DM3D_SF':sd}
parts=[]
ROOT_UUID=uid('root'); ROOT_PATH='/'+ROOT_UUID
sheets={}
def new_sheet(name,title,page):
 s=[A('kicad_sch'),[A('version'),A('20260306')],[A('generator'),'hyottoko-native-generator'],[A('uuid'),uid(name)],[A('paper'),'A3'],form(f'(title_block (title {json.dumps(title)}) (date "2026-10-21") (rev "A-draft-01") (company "Hyottoko / ENGINEERING DRAFT") (comment 1 "NOT FOR FABRICATION - battery, USB and mechanics not released"))'),[A('lib_symbols')]]
 sheets[name]={'sch':s,'symbols':{},'page':str(page)}
 return s
def add(name,ref,libid,value,x,y,nets,fp='',mpn='',status='candidate'):
 x=round(round(x*.65/1.27)*1.27,4);y=round(round(y*.65/1.27)*1.27,4)
 page=sheets[name];s=page['sch'];lib,n=libid.split(':'); ls=get_symbol(lib,n);ls[1]=libid
 if libid not in page['symbols']:
  page['symbols'][libid]=ls; child(s,'lib_symbols').append(ls)
 suid=uid(ref); sym=form(f'(symbol (lib_id {json.dumps(libid)}) (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{suid}"))')
 pins=[]
 for sub in children(ls,'symbol'):
  if sub[1].endswith('_0_1') or sub[1].endswith('_1_1') or sub[1].endswith('_0_0'):
   pins.extend(children(sub,'pin'))
 ext=max([float(child(p,'at')[2]) for p in pins]+[3.81])
 for key,val,yy,hide in [('Reference',ref,y-ext-5.08,False),('Value',value,y-ext-2.54,False),('Footprint',fp,y,True),('Datasheet',next((p[2] for p in children(ls,'property') if p[1]=='Datasheet'),''),y,True),('MPN',mpn,y,True),('Qualification',status,y,True)]:
  e=effects(1.1)
  if hide:e.append([A('hide'),A('yes')])
  px=x;py=yy
  if key in ('Reference','Value'):
   px=x+6.35;py=y+(-1.27 if key=='Reference' else 1.27)
   if len(pins)>6: px=x+10.16;py=y-ext+(-5.08 if key=='Reference' else -2.54)
   e.append([A('justify'),A('left')])
  sym.append([A('property'),key,val,[A('at'),round(px,4),round(py,4),0],e])
 sym.append(form(f'(instances (project "hyottoko-rev-a" (path "{ROOT_PATH}/{uid(name)}" (reference "{ref}") (unit 1))))'))
 # All pads are assigned explicitly, including stacked power/ground pins.
 used={}
 for p in pins:
  no=child(p,'number')[1]; pn=child(p,'name')[1];at=child(p,'at'); px=x+float(at[1]);py=y-float(at[2]);ang=int(at[3])
  sym.append(form(f'(pin {json.dumps(no)} (uuid "{uid(ref+"/pin/"+no)}"))'))
  net=nets.get(no)
  if no not in nets and pn=='GND':net='GND'
  coord=(round(px,4),round(py,4))
  if coord in used:
   assert used[coord]==net,(ref,no,'stacked pin mismatch');continue
  used[coord]=net
  if net is None:
   s.append(form(f'(no_connect (at {px} {py}) (uuid "{uid(ref+"/nc/"+no)}"))'));continue
  dx,dy={0:(-5.08,0),180:(5.08,0),90:(0,5.08),270:(0,-5.08)}[ang]
  ex,ey=round(px+dx,4),round(py+dy,4)
  s.append(form(f'(wire (pts (xy {px} {py}) (xy {ex} {ey})) (stroke (width 0) (type default)) (uuid "{uid(ref+"/wire/"+no)}"))'))
  # Left-pointing label extends out from left-side pins, right-pointing on right.
  la=0 if dx<=0 else 180
  if dy: la=90 if dy>0 else 270
  s.append(form(f'(global_label {json.dumps(net)} (shape passive) (at {ex} {ey} {la}) (effects (font (size 0.9 0.9))) (uuid "{uid(ref+"/label/"+no)}"))'))
 s.append(sym)
 parts.append({'reference':ref,'value':value,'library_id':libid,'mpn':mpn,'footprint':fp,'sheet':name,'qualification':status,'pins':{child(p,'number')[1]:nets.get(child(p,'number')[1], 'GND' if child(p,'name')[1]=='GND' else None) for p in pins}})
def note(name,text,x,y):
 x=round(x*.65,4);y=round(y*.65,4)
 sheets[name]['sch'].append(form(f'(text {json.dumps(text)} (at {x} {y} 0) (effects (font (size 1.2 1.2)) (justify left)) (uuid "{uid(name+text)}"))'))
RFP='Resistor_SMD:R_0603_1608Metric';CFP='Capacitor_SMD:C_0603_1608Metric';CBIG='Capacitor_SMD:C_0805_2012Metric'
def rr(sheet,ref,val,x,y,a,b):add(sheet,ref,'Device:R',val,x,y,{'1':a,'2':b},RFP)
def cc(sheet,ref,val,x,y,a,b,big=False):add(sheet,ref,'Device:C',val,x,y,{'1':a,'2':b},CBIG if big else CFP)
new_sheet('power','Power path / 3.3 V regulator',2)
add('power','J1','Connector:USB_C_Receptacle_USB2.0_16P','USB-C / MPN UNRELEASED',55,80,{p:n for p,n in [('A1','GND'),('A12','GND'),('B1','GND'),('B12','GND'),('A4','VBUS'),('A9','VBUS'),('B4','VBUS'),('B9','VBUS'),('A5','CC1'),('B5','CC2'),('SH','GND')]},status='OPEN: mid-mount MPN/footprint required')
rr('power','R1','5.1k 1%',110,60,'CC1','GND');rr('power','R2','5.1k 1%',155,60,'CC2','GND')
cc('power','C1','1u 16V X7R',110,110,'VBUS','GND')
# USB current defaults to USB100; EN1 is pulled low and may be set high only by an authorised test configuration.
add('power','U2','Battery_Management:BQ24074RGT','BQ24074RGTR',245,90,{'1':'BAT_NTC','2':'VBAT_PROTECTED','3':'VBAT_PROTECTED','4':'GND','5':'GND','6':'USB_ILIM_MODE','7':'USB_PGOOD_N','8':'GND','9':'CHARGE_N','10':'VSYS','11':'VSYS','12':'CHG_ILIM','13':'VBUS','14':None,'15':None,'16':'CHG_ISET','17':'GND'},'Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm',mpn='BQ24074RGTR')
rr('power','R3','8.87k 1%',190,145,'CHG_ISET','GND');rr('power','R4','1.18k 1%',240,145,'CHG_ILIM','GND');rr('power','R5','100k 1%',295,145,'USB_ILIM_MODE','GND')
cc('power','C2','4.7u 10V X5R',330,60,'VBAT_PROTECTED','GND',True);cc('power','C3','4.7u 10V X5R',380,60,'VSYS','GND',True)
add('power','J2','Connector_Generic:Conn_01x03','PROTECTED LiPo + NTC',430,95,{'1':'VBAT_PROTECTED','2':'BAT_NTC','3':'GND'},status='OPEN: protected pack and connection mechanism')
# Regulator enabled by a low-current SPDT switch; neither hard switching the battery nor interrupting charge.
add('power','SW1','Switch:SW_SPDT','POWER / MPN UNRELEASED',90,255,{'1':'VSYS','2':'REG_EN','3':'GND'},status='OPEN: physical low-profile switch')
rr('power','R6','100k 1%',150,260,'REG_EN','GND')
add('power','U3','Regulator_Switching:TPS63031DSK','TPS63031DSKR',245,250,{'1':'+3V3','2':'SW_L2','3':'GND','4':'SW_L1','5':'VSYS','6':'REG_EN','7':'GND','8':'REG_VINA','9':'GND','10':'+3V3','11':'GND'},'Package_SON:WSON-10-1EP_2.5x2.5mm_P0.5mm_EP1.2x2mm',mpn='TPS63031DSKR')
# VINA supplied directly per TI typical application; local bypass is separate from bulk input.
rr('power','R7','0R',185,210,'VSYS','REG_VINA')
add('power','L1','Device:L','1.5uH LPS3015-152MRC',335,220,{'1':'SW_L1','2':'SW_L2'},'Hyottoko:L_Coilcraft_LPS3015',mpn='LPS3015-152MRC',status='CANDIDATE: manufacturer land pattern; sourcing documented; layout/thermal review pending')
cc('power','C4','10u 10V X5R',185,310,'VSYS','GND',True);cc('power','C5','100n 16V X7R',240,310,'REG_VINA','GND');cc('power','C6','10u 10V X5R',300,310,'+3V3','GND',True);cc('power','C7','10u 10V X5R',355,310,'+3V3','GND',True)
# One flag per external/derived domain that lacks an ERC-recognised supply driver.
add('power','#FLG01','power:PWR_FLAG','PWR_FLAG',430,175,{'1':'VBUS'})
add('power','#FLG02','power:PWR_FLAG','PWR_FLAG',480,175,{'1':'GND'})
add('power','#FLG03','power:PWR_FLAG','PWR_FLAG',430,250,{'1':'REG_VINA'})
note('power','USB100 default: charge with player OFF.\n500 mA mode requires source qualification; no USB data interface in v1.\nR_ISET 8.87k: ~100 mA in unrestricted mode; USB100 may reduce it.\nTMR and ITERM intentionally open: manufacturer defaults.\nBAT_NTC requires the selected pack sensor; never substitute a fixed resistor.',40,360)
note('power','DRAFT: USB protection and battery protection architecture\nare not released. J2 accepts a PROTECTED pack only.\nRaw generic 303450 cells are NOT compatible with this draft.\n100 mA charge may require >5 h for a 500 mAh pack.',360,320)
new_sheet('controller','ESP32 Classic Bluetooth controller',3)
mp={'3':'+3V3','8':'ESP_EN','21':'ESP_BOOT_N','30':'SD_SCK_MCU','31':'SD_MOSI_MCU','32':'SD_MISO','34':'SD_CS','33':'LED_STATUS','13':'KEY_PREV_N','14':'KEY_NEXT_N','15':'KEY_PLAY_N','11':'KEY_VOL_DOWN_N','12':'KEY_VOL_UP_N','9':'SD_DETECT_N','10':'CHARGE_N','4':'USB_PGOOD_N','7':'BAT_ADC','35':'UART_RX','36':'UART_TX','22':'BAT_SENSE_EN'}
add('controller','U1','Espressif:ESP32-MINI-1','ESP32-MINI-1-N4',100,120,mp,'Hyottoko:ESP32-MINI-1',mpn='ESP32-MINI-1-N4')
cc('controller','C8','10u 10V X5R',210,60,'+3V3','GND',True);cc('controller','C9','100n 16V X7R',260,60,'+3V3','GND');rr('controller','R8','10k 1%',210,120,'+3V3','ESP_EN');cc('controller','C10','1u 10V X7R',265,120,'ESP_EN','GND');rr('controller','R9','10k 1%',320,120,'+3V3','ESP_BOOT_N')
add('controller','J3','Connector_Generic:Conn_01x06','3.3V UART JIG / NO VBUS',410,90,{'1':'GND','2':'+3V3','3':'UART_RX','4':'UART_TX','5':'ESP_EN','6':'ESP_BOOT_N'},status='OPEN: pogo contact footprint; no fitted header')
rr('controller','R10','10k 1%',210,190,'+3V3','CHARGE_N');rr('controller','R11','10k 1%',265,190,'+3V3','USB_PGOOD_N')
# Sense on VSYS only while MCU on is still at risk of back-power; switch using an output before divider is needed.
# Reserve ADC input behind a connector rather than falsely releasing an unsafe always-on divider.
add('controller','Q1','Transistor_FET:BSS84','BSS84,215',370,195,{'1':'SENSE_GATE','2':'VBAT_PROTECTED','3':'VBAT_SENSE_SW'},'Package_TO_SOT_SMD:SOT-23',mpn='BSS84,215')
add('controller','Q2','Transistor_FET:2N7002','2N7002,215',435,195,{'1':'BAT_SENSE_EN','2':'GND','3':'SENSE_GATE'},'Package_TO_SOT_SMD:SOT-23',mpn='2N7002,215')
rr('controller','R26','1M 1%',370,250,'VBAT_PROTECTED','SENSE_GATE')
rr('controller','R27','100k 1%',435,250,'BAT_SENSE_EN','GND')
rr('controller','R28','100k 1%',210,250,'VBAT_SENSE_SW','BAT_ADC')
rr('controller','R29','100k 1%',270,250,'BAT_ADC','GND')
cc('controller','C18','100n 16V X7R',320,250,'BAT_ADC','GND')
note('controller','GPIO 0, 2, 5, 12, 15: boot straps; user controls avoid these pins.\nGPIO 9/10: leave unused until module flash restrictions are checked.\nInput-only GPIO 34/35/36/39 require external pulls as drawn.\nUART jig is 3.3 V logic. Do not backfeed +3V3 when the player is powered.',40,315)
note('controller','ADC: GPIO4 enables switched 1:2 divider; wait >=50 ms before sampling.\nOpen electrical issues:\nUSB source current selection; ESD; pack protection.\nDo not order or fabricate this revision.',310,355)
new_sheet('storage_controls','microSD / controls / indication',4)
add('storage_controls','J5','Hyottoko:DM3D_SF','DM3D-SF',85,80,{'1':'SD_DAT2','2':'SD_CS','3':'SD_MOSI','4':'+3V3','5':'SD_SCK','6':'GND','7':'SD_MISO','8':'SD_DAT1','9':'SD_DETECT_N','10':'GND','SH':'GND'},'Connector_Card:microSD_HC_Hirose_DM3D-SF',mpn='DM3D-SF',status='pin map reviewed; procurement and geometry qualification pending')
rr('storage_controls','R12','22R',170,50,'SD_SCK_MCU','SD_SCK');rr('storage_controls','R13','22R',220,50,'SD_MOSI_MCU','SD_MOSI');cc('storage_controls','C11','10u 10V X5R',275,50,'+3V3','GND',True);cc('storage_controls','C12','100n 16V X7R',325,50,'+3V3','GND')
rr('storage_controls','R25','10k 1%',375,50,'+3V3','SD_MOSI')
for ref,net,x in [('R14','SD_CS',170),('R15','SD_MISO',220),('R16','SD_DAT1',275),('R17','SD_DAT2',325)]:rr('storage_controls',ref,'10k 1%',x,110,'+3V3',net)
# Physical card detector supplied on the selected connector but missing from generic symbol.
# Detector is part of J5, pads 9/10, not a separate purchased switch.
rr('storage_controls','R18','10k 1%',470,90,'+3V3','SD_DETECT_N')
for i,(net,label) in enumerate([('KEY_PREV_N','PREV'),('KEY_NEXT_N','NEXT'),('KEY_PLAY_N','PLAY / PAIR'),('KEY_VOL_DOWN_N','VOL-'),('KEY_VOL_UP_N','VOL+')]):
 x=65+i*90
 add('storage_controls',f'SW{i+3}','Switch:SW_Push',label+' / MPN OPEN',x,210,{'1':net,'2':'GND'},status='OPEN: low-profile physical button')
 rr('storage_controls',f'R{i+19}','10k 1%',x,170,'+3V3',net)
 cc('storage_controls',f'C{i+13}','10n 16V',x,260,net,'GND')
rr('storage_controls','R24','2.2k 1%',190,330,'LED_STATUS','LED_ANODE')
add('storage_controls','D1','Device:LED','STATUS LED / low-current',270,330,{'1':'GND','2':'LED_ANODE'},'LED_SMD:LED_0603_1608Metric',status='OPEN: LED MPN and lightpipe')
note('storage_controls','microSD: SPI mode, 3.3 V only. Card must be removed with power OFF.\nGPIO assignments are defined in controller sheet and connectivity.json.\nDebounce in firmware; long PLAY press enters pairing.\nDo not select the first discovered Bluetooth device if multiple candidates exist.',40,380)
# Root sheet contains scope/status and a navigable hierarchy.
root=new_sheet('root','Hyottoko first prototype - design review draft',1);child(root,'uuid')[1]=ROOT_UUID
note('root','FIRST PROTOTYPE / REV A - DRAFT 01\n86 x 54.7 x 4.9 mm target. Architecture: Classic ESP32 + microSD + A2DP Source.\nThis schematic is a working draft. It is NOT released for PCB fabrication.\nOpen parts and electrical issues are listed in docs/prototype-plan.md.',40,45)
for i,(name,title) in enumerate([('power','Power path'),('controller','ESP32 controller'),('storage_controls','Storage and controls')]):
 x=round((55+i*165)*.65,4);y=65
 root.append(form(f'(sheet (at {x} {y}) (size 91 35.75) (stroke (width 0) (type default)) (fill (color 0 0 0 0)) (uuid "{uid(name)}") (property "Sheetname" {json.dumps(title)} (at {x} {y-2} 0) (effects (font (size 1.27 1.27)) (justify left))) (property "Sheetfile" "{name}.kicad_sch" (at {x} {y+37.75} 0) (effects (font (size 1.27 1.27)) (justify left))) (instances (project "hyottoko-rev-a" (path "{ROOT_PATH}" (page "{sheets[name]["page"]}")))))'))
note('root','Release gates:\n1. Qualify exact USB, protected battery, controls, inductor and all passive MPNs.\n2. Close battery ADC, ESD and USB current-limit design; review datasheet pinouts.\n3. Validate connector 3D envelopes and physical pinouts.\n4. ERC is a connectivity check, not proof of circuit functionality.\n5. PCB, printed enclosure and firmware must be designed and verified together.',40,225)
root.append(form('(sheet_instances (path "/" (page "1")))'))
for name,p in sheets.items():
 p['sch'].append(form('(embedded_fonts no)'))
 filename='hyottoko-rev-a' if name=='root' else name
 (OUT/(filename+'.kicad_sch')).write_text(dumps(p['sch'])+'\n')
(OUT/'connectivity.json').write_text(json.dumps(parts,ensure_ascii=False,indent=2)+'\n')
with (OUT/'bom-draft.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=['reference','value','mpn','footprint','sheet','qualification']);w.writeheader();w.writerows({k:p[k] for k in w.fieldnames} for p in parts if not p['reference'].startswith('#'))
# Vendor the exact used module footprint; preserve upstream licensing.
fpdir=OUT/'libraries/Hyottoko.pretty';fpdir.mkdir(exist_ok=True)
import shutil
shutil.copyfile(R/'tools/espressif-kicad/footprints/Espressif.pretty/ESP32-MINI-1.kicad_mod',fpdir/'ESP32-MINI-1.kicad_mod')
shutil.copyfile(R/'tools/espressif-kicad/LICENSE.md',OUT/'libraries/LICENSE-Espressif.md')
modeldir=OUT/'libraries/3dmodels';modeldir.mkdir(exist_ok=True)
shutil.copyfile(R/'tools/espressif-kicad/3dmodels/espressif.3dshapes/ESP32-MINI-1.STEP',modeldir/'ESP32-MINI-1.STEP')
fpfile=fpdir/'ESP32-MINI-1.kicad_mod'
fptext=fpfile.read_text().replace('${KICAD8_3RD_PARTY}/3dmodels/com_github_espressif_kicad-libraries/espressif.3dshapes/ESP32-MINI-1.STEP','${KIPRJMOD}/libraries/3dmodels/ESP32-MINI-1.STEP')
fpfile.write_text(fptext)
(OUT/'fp-lib-table').write_text('(fp_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.pretty") (options "") (descr "Project-local manufacturer footprints")))\n')
(OUT/'libraries/Espressif.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),[A('version'),A('20251024')],[A('generator'),'hyottoko-library-snapshot'],get_symbol('Espressif','ESP32-MINI-1')])+'\n')
(OUT/'libraries/Hyottoko.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),[A('version'),A('20251024')],[A('generator'),'hyottoko-native-generator'],sd])+'\n')
(OUT/'sym-lib-table').write_text('(sym_lib_table (lib (name \"Espressif\") (type \"KiCad\") (uri \"${KIPRJMOD}/libraries/Espressif.kicad_sym\") (options \"\") (descr \"Manufacturer symbol snapshot\")) (lib (name \"Hyottoko\") (type \"KiCad\") (uri \"${KIPRJMOD}/libraries/Hyottoko.kicad_sym\") (options \"\") (descr \"Project symbols\")))\n')
print(len(parts),'components including power flags; draft generated')
