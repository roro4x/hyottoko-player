"""Native MCU/clock review schematic for the wired STM32 player."""
from pathlib import Path
import json,csv,hashlib
from native_schematic import Sheet,form,native
from sexp import children,child,Atom as A
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25';OUT=BASE/'controller';OUT.mkdir(exist_ok=True)
contract=BASE/'interface-contract/pin-clock-contract.json';data=json.loads(contract.read_text())
PROJECT='hyottoko-stm32-core'
sheet=Sheet(PROJECT,'core','STM32L496 wired core / external interfaces still open')
title=child(sheet.sch,'title_block');child(title,'date')[1]='2026-10-22';child(title,'rev')[1]='STM32-core-01'

pins={str(i):None for i in range(1,65)}
for row in data['assignments']:pins[row['pin']]=row['net']
for key,numbers in data['power_pins'].items():
    for number in numbers:pins[number]='GND' if key in ['VSS','VSSA'] else '+3V3'
pins.update({'7':'MCU_NRST','60':'MCU_BOOT0','46':'MCU_SWDIO','49':'MCU_SWCLK'})
sheet.add('U101','MCU_ST_STM32L4:STM32L496RETx','STM32L496RET6',95.25,134.62,pins,
          'Package_QFP:LQFP-64_10x10mm_P0.5mm','STM32L496RET6',
          'Native pin map checked; retail candidate documented; full board/power/firmware open')
for symbol in children(sheet.sch,'symbol'):
    if child(symbol,'property') and child(symbol,'property')[2]=='U101':
        for prop in children(symbol,'property'):
            if prop[1] in ['Reference','Value']:child(prop,'at')[1:3]=[69.85,66.04 if prop[1]=='Reference' else 68.58]

# Power pins share one visible bus/label per rail, avoiding overlapping labels
# on the 2.54mm-spaced native symbol pins. Preserve every native pin and stub.
mcu_symbol=native('MCU_ST_STM32L4','STM32L496RETx')
native_pins={str(child(p,'number')[1]):p for sub in children(mcu_symbol,'symbol') for p in children(sub,'pin')}
for rail,numbers in [('+3V3',['1','19','32','64','13','48']),('GND',['18','31','47','63','12'])]:
    label_ids={sheet.uid('U101label'+p) for p in numbers}
    sheet.sch[:]=[n for n in sheet.sch if not(isinstance(n,list) and n and n[0]=='global_label' and child(n,'uuid')[1] in label_ids)]
    endpoints=set()
    for number in numbers:
        at=child(native_pins[number],'at');dy=-5.08 if int(at[3])==270 else 5.08
        endpoints.add((round(95.25+float(at[1]),4),round(134.62-float(at[2])+dy,4)))
    xs=sorted(x for x,y in endpoints);ys={y for x,y in endpoints};assert len(ys)==1
    y=ys.pop();x0,x1=min(xs),max(xs)
    sheet.sch.append(form(f'(wire (pts (xy {x0} {y}) (xy {x1} {y})) (stroke (width 0) (type default)) (uuid "{sheet.uid(rail+"bus")}"))'))
    for x in xs[1:-1]:
        sheet.sch.append(form(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid "{sheet.uid(rail+str(x))}"))'))
    sheet.sch.append(form(f'(wire (pts (xy {x0-5.08} {y}) (xy {x0} {y})) (stroke (width 0) (type default)) (uuid "{sheet.uid(rail+"labelwire")}"))'))
    # The left endpoint is a T after adding the short label extension.
    sheet.sch.append(form(f'(junction (at {x0} {y}) (diameter 0) (color 0 0 0 0) (uuid "{sheet.uid(rail+"leftjunction")}"))'))
    sheet.sch.append(form(f'(global_label "{rail}" (shape passive) (at {x0-5.08} {y} 0) (effects (font (size .9 .9)) (justify right)) (uuid "{sheet.uid(rail+"buslabel")}"))'))

# Verify the generic oscillator symbol has precisely the manufacturer's map.
osc=native('Oscillator','ASE-xxxMHz')
oscmap={str(child(p,'number')[1]):str(child(p,'name')[1]) for sub in children(osc,'symbol') for p in children(sub,'pin')}
assert set(oscmap)=={'1','2','3','4'},oscmap
sheet.add('Y101','Oscillator:ASE-xxxMHz','KC3225K22.5792C10E00',210.82,40.64,
          {'1':'+3V3','2':'GND','3':'HSE_SOURCE','4':'+3V3'},
          'Hyottoko:Oscillator_Kyocera_KC3225K','KC3225K22.5792C10E00',
          'ChipDip 8004959722 MOQ1; datasheet reviewed; HSE bypass input',
          datasheet='https://static.chipdip.ru/lib/832/DOC011832622.pdf')
for symbol in children(sheet.sch,'symbol'):
    if child(symbol,'property') and child(symbol,'property')[2]=='Y101':
        for prop in children(symbol,'property'):
            if prop[1] in ['Reference','Value']:child(prop,'at')[1:3]=[220.98,20.32 if prop[1]=='Reference' else 22.86]
def resistor(n,value,x,y,a,b,mpn=''):
    sheet.add('R'+str(n),'Device:R',value,x,y,{'1':a,'2':b},'Resistor_SMD:R_0603_1608Metric',mpn)
def capacitor(n,value,x,y,a='+3V3',b='GND'):
    sheet.add('C'+str(n),'Device:C',value,x,y,{'1':a,'2':b},'Capacitor_SMD:C_0603_1608Metric')
resistor(101,'0R / HSE link',281.94,40.64,'HSE_SOURCE','HSE_IN','RC0603JR-070RL')
capacitor(110,'100n / Y101',345.44,40.64)
resistor(102,'10k / BOOT0',190.5,81.28,'MCU_BOOT0','GND','RC0603FR-0710KL')
resistor(103,'10k / NRST',269.24,81.28,'+3V3','MCU_NRST','RC0603FR-0710KL')
capacitor(109,'100n / NRST',345.44,81.28,'MCU_NRST')
resistor(104,'2.2k / I2C',190.5,121.92,'+3V3','I2C_SCL','RC0603FR-072K2L')
resistor(105,'2.2k / I2C',269.24,121.92,'+3V3','I2C_SDA','RC0603FR-072K2L')
resistor(106,'100k / codec reset',345.44,121.92,'AUDIO_RESET_N','GND','RC0603FR-07100KL')
for number,x,label in [(101,190.5,'VDD pin19'),(102,251.46,'VDD pin32'),(103,312.42,'VDD pin64')]:
    capacitor(number,'100n / '+label,x,167.64)
capacitor(104,'4.7u / bulk',190.5,205.74)
capacitor(105,'100n / VBAT',251.46,205.74)
capacitor(106,'100n / VDDUSB',312.42,205.74)
capacitor(107,'1u / VDDA',190.5,243.84)
capacitor(108,'100n / VDDA',251.46,243.84)
for n,x,src,dst in [(111,190.5,'MCU_I2S_BCLK','I2S_BCLK'),
                     (112,251.46,'MCU_I2S_LRCLK','I2S_LRCLK'),
                     (113,312.42,'MCU_I2S_DOUT','I2S_DOUT')]:
    resistor(n,'33R / SAI source',370.84 if n==113 else x,233.68 if n==113 else 269.24,src,dst,'RC0603FR-0733RL')
for i,(net,y) in enumerate([('+3V3',205.74),('GND',220.98),('MCU_SWDIO',236.22),
                            ('MCU_SWCLK',251.46),('MCU_NRST',266.70)],101):
    sheet.add('TP'+str(i),'Connector:TestPoint',net,40.64,y,{'1':net},
              'TestPoint:TestPoint_Pad_D1.0mm',status='Copper test pad; programmer access with case open',in_bom=False)
for ref,net,x in [('FLG101','+3V3',40.64),('FLG102','GND',81.28)]:
    sheet.add(ref,'power:PWR_FLAG','PWR_FLAG',x,40.64,{'1':net},in_bom=False,
              status='Review boundary: rail supplied by future power sheet; not proof of regulator')
sheet.note('HSE BYPASS: active oscillator to PH0/pin5; PH1/pin6 NC; no crystal capacitors.',30.48,20.32)
sheet.note('79.0272MHz CPU; SAI master 44.1kHz /128fs. Other sheets and firmware pending.',30.48,25.4)
sheet.note('All MCU power domains 3V3; USB data NC.',30.48,193.04)
sheet.write(OUT/(PROJECT+'.kicad_sch'))
(OUT/(PROJECT+'.kicad_pro')).write_text('{}\n')
(OUT/'connectivity.json').write_text(json.dumps(dict(status='CORE_REVIEW_SCHEMATIC',parts=sheet.parts,
    expected_mcu_pins=pins,oscillator_native_pin_names=oscmap,
    scope='Core only: external SD/buttons/charger and codec reside outside this project',
    source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),contract]}),indent=2)+'\n')
with (OUT/'bom-draft.csv').open('w') as f:
    writer=csv.writer(f);writer.writerow(['Reference','Value','MPN','Footprint','Qualification'])
    for part in sheet.parts:
        if part['in_bom']:writer.writerow([part[k] for k in ['reference','value','mpn','footprint','qualification']])

lib=BASE/'libraries/Hyottoko.pretty';lib.mkdir(exist_ok=True)
text=['(footprint "Oscillator_Kyocera_KC3225K" (version 20240108) (generator "hyottoko")',
      '(layer "F.Cu") (attr smd)',
      '(property "Reference" "Y" (at 0 -2.2) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
      '(property "Value" "KC3225K" (at 0 2.2) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
      '(fp_rect (start -1.6 -1.25) (end 1.6 1.25) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
      '(fp_rect (start -2.1 -1.65) (end 2.1 1.65) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))']
for no,x,y in [(1,-1.1,.875),(2,1.1,.875),(3,1.1,-.875),(4,-1.1,-.875)]:
    text.append(f'(pad "{no}" smd rect (at {x} {y}) (size 1.2 0.95) (layers "F.Cu" "F.Paste" "F.Mask"))')
text+=['(fp_line (start -1.95 -0.3) (end -1.95 0.3) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
       '(fp_line (start 1.95 -0.3) (end 1.95 0.3) (stroke (width 0.12) (type default)) (layer "F.SilkS"))',
       '(fp_circle (center -1.95 0.55) (end -1.85 0.55) (stroke (width 0.1) (type default)) (fill none) (layer "F.SilkS"))',')']
(lib/'Oscillator_Kyocera_KC3225K.kicad_mod').write_text('\n'.join(text)+'\n')
(OUT/'fp-lib-table').write_text('(fp_lib_table\n (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/../libraries/Hyottoko.pretty") (options "") (descr "Wired player local parts"))\n)\n')
print(json.dumps(dict(status='CORE_NATIVE_FILES_WRITTEN',parts=len(sheet.parts),mcu_pins=len(pins))))
