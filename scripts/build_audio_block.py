"""Native KiCad audio block; manufacturer pin map, independent of Rev A.

Generates a review block, not a complete player or a fabrication release.
The Copilot component catalogue was unavailable; no catalogue part IDs invented.
"""
from pathlib import Path
import copy, csv, json, uuid
from sexp import Atom as A, loads, dumps, child, children

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/blocks/audio'
LIBS = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')
PROJECT = 'hyottoko-audio'
OUT.mkdir(parents=True, exist_ok=True)
(OUT/'libraries/Hyottoko.pretty').mkdir(parents=True, exist_ok=True)
project_path = OUT/(PROJECT+'.kicad_pro')
if not project_path.exists(): project_path.write_text('{}\n')
def uid(s): return str(uuid.uuid5(uuid.NAMESPACE_URL, 'hyottoko/audio-block/'+s))
def form(s): return loads(s)
def fx(size=1): return form(f'(effects (font (size {size} {size})))')
cache = {}
def native(lib, name):
    if lib not in cache:
        cache[lib] = {s[1]: s for s in children(loads((LIBS/(lib+'.kicad_sym')).read_text()), 'symbol')}
    s = copy.deepcopy(cache[lib][name]); base = child(s,'extends')
    if not base: return s
    parent = native(lib,base[1]); parent[1] = name
    for sub in children(parent,'symbol'): sub[1] = sub[1].replace(base[1]+'_',name+'_')
    props = {p[1]: p for p in children(s,'property')}
    parent = [x for x in parent if not(isinstance(x,list) and x and x[0]=='property' and x[1] in props)]
    parent.extend(props.values())
    return parent

# SLAS649C pp4-6, RSB QFN only; thermal pad is numbered 41 in TI land pattern.
pin_names = ['DVSS1','DVSS2','RESET_N','GPIO_MFP5','MCLK','BCLK','WCLK',
 'DIN_MFP1','DOUT_MFP2','IOVDD','IOVSS','SCLK_MFP3','SCL_SS','SDA_MOSI',
 'MISO_MFP4','SPI_SELECT','IN1_L','IN1_R','IN2_L','IN2_R','AVSS','REF',
 'MICBIAS','IN3_L','IN3_R','LOL','LOR','GND_SENSE','AVDD','VSYS','HPL',
 'DRVDD_HP','HPR','MICDET','VNEG','FLY_N','DVSS_CP','FLY_P','DVDD_CP','DVDD','EP']
power_in = {1,2,10,11,21,29,30,32,37,39,40,41}
outputs = {9,15,22,23,26,27,31,33}
bidir = {4,6,7,14}
codec = form('(symbol "TLV320AIC3206_RSB" (pin_names (offset 1.0)) (in_bom yes) (on_board yes))')
for key,val in [('Reference','U'),('Value','TLV320AIC3206_RSB'),
 ('Datasheet','https://www.ti.com/lit/ds/symlink/tlv320aic3206.pdf')]:
    codec.append([A('property'),key,val,form('(at 0 0 0)'),fx()])
body = form('(symbol "TLV320AIC3206_RSB_0_1" (rectangle (start -20.32 55.88) (end 20.32 -55.88) (stroke (width 0.254) (type default)) (fill (type background))))')
unit = [A('symbol'),'TLV320AIC3206_RSB_1_1']
for n,name in enumerate(pin_names,1):
    left = n<=21; row = n-1 if left else n-22
    x = -25.4 if left else 25.4; y = 50.8-row*5.08; angle = 0 if left else 180
    kind = 'power_in' if n in power_in else 'output' if n in outputs else 'bidirectional' if n in bidir else 'passive' if n in {35,36,38} else 'input'
    unit.append(form(f'(pin {kind} line (at {x} {y} {angle}) (length 5.08) (name "{name}" (effects (font (size 1 1)))) (number "{n}" (effects (font (size 1 1)))))'))
codec.extend([body,unit])
custom = {'TLV320AIC3206_RSB':codec}
# Nexperia PESD5V0S2BT datasheet, pin table p2 and bidirectional application p7.
# Functional block symbol: each line has a bidirectional TVS path to pin 3.
esd = form('(symbol "PESD5V0S2BT" (pin_names (offset 0.5)) (in_bom yes) (on_board yes) (property "Reference" "D" (at 0 0 0) (effects (font (size 1 1)))) (property "Value" "PESD5V0S2BT" (at 0 0 0) (effects (font (size 1 1)))) (property "Datasheet" "https://assets.nexperia.com/documents/data-sheet/PESD5V0S2BT.pdf" (at 0 0 0) (effects (font (size 1 1)) (hide yes))))')
esd.append(form('(symbol "PESD5V0S2BT_0_1" (rectangle (start -5.08 7.62) (end 5.08 -7.62) (stroke (width 0.254) (type default)) (fill (type background))) (text "BIDIR" (at 0 -2.54 0) (effects (font (size 0.85 0.85)))) (text "2 x TVS" (at 0 -5.08 0) (effects (font (size 0.85 0.85)))))'))
eu=[A('symbol'),'PESD5V0S2BT_1_1']
for n,label,x,y,angle in [(1,'L',-10.16,5.08,0),(2,'R',-10.16,0,0),(3,'GND',10.16,5.08,180)]:
    eu.append(form(f'(pin passive line (at {x} {y} {angle}) (length 5.08) (name "{label}" (effects (font (size 0.85 0.85)))) (number "{n}" (effects (font (size 1 1)))))'))
esd.append(eu);custom['PESD5V0S2BT']=esd

sch = form(f'(kicad_sch (version 20260306) (generator "hyottoko-audio-generator") (uuid "{uid("root")}") (paper "A3") (title_block (title "Wired audio block / review only") (date "2026-10-21") (rev "B-audio-02") (company "Hyottoko") (comment 1 "NOT FOR FABRICATION: jack and full power path open; TVS board validation pending")) (lib_symbols))')
parts=[]; inserted=set()
def add(ref,libid,value,x,y,nets,fp='',mpn='',status='MPN qualification pending'):
    lib,name=libid.split(':'); ls=copy.deepcopy(custom[name]) if lib=='Hyottoko' else native(lib,name)
    ls[1]=libid
    if libid not in inserted:child(sch,'lib_symbols').append(ls);inserted.add(libid)
    symbol=form(f'(symbol (lib_id {json.dumps(libid)}) (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(ref)}"))')
    iscodec=ref=='U201'
    for key,val,hidden in [('Reference',ref,False),('Value',value,False),('Footprint',fp,True),('Datasheet',next((p[2] for p in children(ls,'property') if p[1]=='Datasheet'),''),True),('MPN',mpn,True),('Qualification',status,True)]:
        e=fx(1.1); e.append([A('justify'),A('left')])
        if hidden:e.append([A('hide'),A('yes')])
        px=x-20.32 if iscodec else x+6.35
        py=y-60.96+(0 if key=='Reference' else 2.54) if iscodec else y+(-1.27 if key=='Reference' else 1.27)
        if ref=='U202': px=x-7.62;py=y+(-12.7 if key=='Reference' else -10.16)
        symbol.append([A('property'),key,val,[A('at'),px,round(py,4),0],e])
    symbol.append(form(f'(instances (project "{PROJECT}" (path "/{uid("root")}" (reference "{ref}") (unit 1))))'))
    pinmap={}
    for sub in children(ls,'symbol'):
        if not sub[1].endswith(('_0_1','_1_1','_0_0')):continue
        for p in children(sub,'pin'):
            no=str(child(p,'number')[1]); net=nets.get(no); pinmap[no]=net
            at=child(p,'at');px=round(x+float(at[1]),4);py=round(y-float(at[2]),4)
            symbol.append(form(f'(pin "{no}" (uuid "{uid(ref+"pin"+no)}"))'))
            if net is None:
                sch.append(form(f'(no_connect (at {px} {py}) (uuid "{uid(ref+"nc"+no)}"))'));continue
            dx,dy={0:(-5.08,0),180:(5.08,0),90:(0,5.08),270:(0,-5.08)}[int(at[3])]
            ex,ey=round(px+dx,4),round(py+dy,4)
            sch.append(form(f'(wire (pts (xy {px} {py}) (xy {ex} {ey})) (stroke (width 0) (type default)) (uuid "{uid(ref+"wire"+no)}"))'))
            # Explicit justification keeps the global-label box and its text
            # outside the pin; defaults cause text/box overlap in native export.
            angle=0 if dx<0 else 180
            justify='right' if dx<0 else 'left'
            sch.append(form(f'(global_label {json.dumps(net)} (shape passive) (at {ex} {ey} {angle}) (effects (font (size 0.9 0.9)) (justify {justify})) (uuid "{uid(ref+"label"+no)}"))'))
    sch.append(symbol)
    parts.append(dict(reference=ref,value=value,mpn=mpn,footprint=fp,qualification=status,pins=pinmap))
def cap(n,val,x,y,a,b='GND',large=False):
    add('C'+str(n),'Device:C',val,x,y,{'1':a,'2':b},'Capacitor_SMD:C_0805_2012Metric' if large else 'Capacitor_SMD:C_0603_1608Metric')
def res(n,val,x,y,a,b):
    add('R'+str(n),'Device:R',val,x,y,{'1':a,'2':b},'Resistor_SMD:R_0603_1608Metric')
def note(text,x,y):
    sch.append(form(f'(text {json.dumps(text)} (at {x} {y} 0) (effects (font (size 1.1 1.1)) (justify left)) (uuid "{uid(text)}"))'))

conn={str(n):None for n in range(1,42)}
for n in [1,2,11,16,21,37,41]:conn[str(n)]='GND'
for n in [29,32,39,40]:conn[str(n)]='+1V8_AUDIO'
conn.update({'3':'AUDIO_RESET_N','4':'AUDIO_GPIO_UNUSED','5':'GND',
 '6':'I2S_BCLK','7':'I2S_LRCLK','8':'I2S_DOUT','10':'+3V3',
 '12':'GND','13':'I2C_SCL','14':'I2C_SDA','22':'AUDIO_REF',
 '28':'HP_SENSE','30':'+3V3','31':'HP_L','33':'HP_R',
 '35':'AUDIO_VNEG','36':'AUDIO_FLY_N','38':'AUDIO_FLY_P'})
for n in [17,18,19,20,24,25]:conn[str(n)]='AUDIO_ANALOG_UNUSED'
add('U201','Hyottoko:TLV320AIC3206_RSB','TLV320AIC3206IRSBR',91.44,111.76,conn,
    'Hyottoko:WQFN_TI_RSB0040B','TLV320AIC3206IRSBR','Candidate; RSB pin map reviewed; full integration pending')
add('U202','Regulator_Linear:TPS7A20xxxDBV','TPS7A2018PDBVR',251.46,45.72,
    {'1':'+3V3','2':'GND','3':'+3V3','4':None,'5':'+1V8_AUDIO'},
    'Package_TO_SOT_SMD:SOT-23-5','TPS7A2018PDBVR','Candidate; RF supplier under order; thermal review pending')
cap(201,'4.7u 10V X7R',190.5,45.72,'+3V3',large=True)
cap(202,'4.7u 10V X7R',317.5,45.72,'+1V8_AUDIO',large=True)
for n,x,y,net in [(203,190.5,81.28,'+3V3'),(204,251.46,81.28,'+3V3'),
 (205,317.5,81.28,'+1V8_AUDIO'),(206,190.5,116.84,'+1V8_AUDIO'),
 (207,251.46,116.84,'+1V8_AUDIO'),(208,317.5,116.84,'+1V8_AUDIO')]:
    cap(n,'100n 10V X7R',x,y,net)
cap(209,'10u 10V X7R / CP',190.5,152.4,'+1V8_AUDIO',large=True)
cap(210,'2.2u 10V X7R / FLY',251.46,152.4,'AUDIO_FLY_P','AUDIO_FLY_N',True)
cap(211,'2.2u 10V X7R / HOLD',317.5,152.4,'AUDIO_VNEG',large=True)
cap(212,'10u 10V X7R / REF',190.5,187.96,'AUDIO_REF',large=True)
cap(213,'100n 10V X7R',251.46,187.96,'AUDIO_ANALOG_UNUSED')
res(201,'0R / return at jack',317.5,187.96,'HP_RETURN','GND')
res(202,'0R / Kelvin sense',190.5,223.52,'HP_SENSE','HP_RETURN')
res(203,'100k / reset default LOW',251.46,223.52,'AUDIO_RESET_N','GND')
res(204,'100k / unused GPIO',317.5,223.52,'AUDIO_GPIO_UNUSED','GND')
res(205,'4.7k / I2C pullup',40.64,203.2,'I2C_SCL','+3V3')
res(206,'4.7k / I2C pullup',101.6,203.2,'I2C_SDA','+3V3')
add('D201','Hyottoko:PESD5V0S2BT','PESD5V0S2BT,215',375.92,238.76,
    {'1':'HP_L','2':'HP_R','3':'GND'},'Package_TO_SOT_SMD:SOT-23','PESD5V0S2BT,215',
    'Candidate; AN-CHIP under order MOQ50; device ESD rating does not certify assembled player')
for ref,net,x in [('#FLG201','+3V3',40.64),('#FLG202','GND',101.6)]:
    add(ref,'power:PWR_FLAG','PWR_FLAG',x,238.76,{'1':net})
note('I2C control, address 0x18 (7 bit). I2S slave; PLL input BCLK.\nMCLK and unused SCLK grounded. ADC / MICDET / MICBIAS disabled.\nHost holds RESET LOW until all supplies settle. No independent LDO gating.\nD201: bipolar TVS at future jack; short separate GND surge return.\nHP_L / HP_R / HP_RETURN still need a qualified headphone jack.',30.48,269.24)
note('C203: IOVDD10; C204: VSYS30; C205: DVDD40; C206: AVDD29\nC207: DRVDD_HP32; C208+C209: DVDD_CP39 close to DVSS_CP37\nC210: pins38-36; C211: pin35-GND; C212: REF22-GND\nR201 at jack return; R202 has no headphone load current.\nPassives: exact MPN / DC-bias / availability still OPEN.',180.34,269.24)
sch.append(form('(sheet_instances (path "/" (page "1")))'));sch.append(form('(embedded_fonts no)'))
(OUT/(PROJECT+'.kicad_sch')).write_text(dumps(sch)+'\n')
(OUT/'connectivity.json').write_text(json.dumps(parts,indent=2)+'\n')
with (OUT/'bom-draft.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=['reference','value','mpn','footprint','qualification']);w.writeheader()
    w.writerows({k:p[k] for k in w.fieldnames} for p in parts if not p['reference'].startswith('#'))
(OUT/'libraries/Hyottoko.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),form('(version 20251024)'),form('(generator "hyottoko-audio-generator")'),codec,esd])+'\n')
(OUT/'sym-lib-table').write_text('(sym_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.kicad_sym") (options "") (descr "Manufacturer pin map; review draft")))\n')
(OUT/'fp-lib-table').write_text('(fp_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "${KIPRJMOD}/libraries/Hyottoko.pretty") (options "") (descr "TI RSB0040B land pattern")))\n')

# TI RSB0040B drawing 4219094/C 03/2026, datasheet pp49-50.
fp=form('(footprint "WQFN_TI_RSB0040B" (version 20260206) (generator "hyottoko-audio-generator") (layer "F.Cu") (descr "TI RSB0040B, 5x5mm, 0.4mm pitch, EP3.5; no via-in-pad; review draft") (attr smd))')
for key,value,y,layer in [('Reference','REF**',-3.4,'F.SilkS'),('Value','WQFN_TI_RSB0040B',3.4,'F.Fab')]:
    fp.append(form(f'(property "{key}" "{value}" (at 0 {y}) (layer "{layer}") (effects (font (size 0.8 0.8) (thickness 0.12))))'))
for n in range(1,41):
    side=(n-1)//10;i=(n-1)%10;v=round(-1.8+i*.4,4)
    x,y,rot=[(-2.4,v,0),(v,2.4,90),(2.4,-v,0),(-v,-2.4,90)][side]
    fp.append(form(f'(pad "{n}" smd roundrect (at {x} {y} {rot}) (size 0.6 0.2) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))'))
fp.append(form('(pad "41" smd rect (at 0 0) (size 3.5 3.5) (layers "F.Cu" "F.Mask"))'))
for x in [-1.125,-.375,.375,1.125]:
    for y in [-1.125,-.375,.375,1.125]:
        fp.append(form(f'(pad "" smd roundrect (at {x} {y}) (size 0.55 0.55) (layers "F.Paste") (roundrect_rratio 0.09))'))
for size,layer,width in [(5,'F.Fab',.1),(5.9,'F.CrtYd',.05)]:
    h=size/2
    fp.append(form(f'(fp_rect (start {-h} {-h}) (end {h} {h}) (stroke (width {width}) (type default)) (fill none) (layer "{layer}"))'))
fp.append(form('(fp_circle (center -2.9 -2.4) (end -2.8 -2.4) (stroke (width 0.12) (type default)) (fill none) (layer "F.SilkS"))'))
(OUT/'libraries/Hyottoko.pretty/WQFN_TI_RSB0040B.kicad_mod').write_text(dumps(fp)+'\n')
print(f'Generated {len(parts)} symbols; audio review block, NOT a complete prototype.')
