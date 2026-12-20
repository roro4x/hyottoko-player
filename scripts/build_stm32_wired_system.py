"""Compose the wired STM32 system from current frozen native source sheets.

Does not copy the ESP32 PCB or assume its power budget applies to STM32.
External rails, passives, battery and full firmware are still being qualified.
"""
from pathlib import Path
import copy,csv,hashlib,json,shutil,uuid
from native_schematic import Sheet,native
from sexp import Atom as A,loads,dumps,children,child
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25';OUT=BASE/'system';OUT.mkdir(exist_ok=True)
PROJECT='hyottoko-stm32-wired'
def uid(text):return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/stm32-system/'+text))
def form(text):return loads(text)
root_id=uid('root');rows=[];references=set();sources={}
legacy=json.loads((ROOT/'hardware/pwm-draft/connectivity.json').read_text())
core=json.loads((BASE/'controller/connectivity.json').read_text())['parts']
audio=json.loads((ROOT/'hardware/blocks/audio/connectivity.json').read_text())
# Main SD series resistors live on the storage sheet. These aliases put the
# MCU on their source side; no bypass from the MCU to the socket is retained.
aliases={'SD_SCK':'SD_SCK_MCU','SD_MOSI':'SD_MOSI_MCU'}
storage_alias={'SD_CS':'SD_CS_N','KEY_PLAY_N':'BTN_PLAY_N','KEY_PREV_N':'BTN_PREV_N',
 'KEY_NEXT_N':'BTN_NEXT_N','KEY_VOL_UP_N':'BTN_VOL_UP_N','KEY_VOL_DOWN_N':'BTN_VOL_DOWN_N',
 'LED_STATUS':'STATUS_LED_CONTROL'}
sense_alias={'BAT_ADC':'BATTERY_ADC','BAT_SENSE_EN':'BATTERY_SENSE_ENABLE'}

# Generate a clean monitor sheet from the nine retained component contracts.
# ESP32's reset/bootstrap, module and UART connector are not copied.
monitor=Sheet(PROJECT,'monitor','Battery sense and charger status / STM32 review')
monitor_refs=['R10','R11','Q1','Q2','R26','R27','R28','R29','C18']
monitor_parts=[]
for index,ref in enumerate(monitor_refs):
    p=next(p for p in legacy if p['reference']==ref)
    pinmap={n:sense_alias.get(net,net) for n,net in p['pins'].items()}
    x=[76.2,190.5,304.8][index%3];y=[66.04,124.46,182.88][index//3]
    monitor.add(ref,p['library_id'],p['value'],x,y,pinmap,p['footprint'],p['mpn'],p['qualification'])
monitor.note('Switched 100k/100k divider and 100n filter are reused. ADC acquisition/settling on STM32 still open.',30.48,228.6)
monitor.note('PB12 TEMPERATURE_OK and PB13 CHARGE_INHIBIT remain unjoined; no direct 5V guard connection.',30.48,236.22)
monitor.note('CHARGE_N / USB_PGOOD_N: BQ open-drain outputs with 3V3 pull-ups. Battery protected-pack MPN open.',30.48,243.84)
monitor.write(OUT/'monitor.kicad_sch');monitor_parts=monitor.parts

# Numeric manufacturer pin mapping on the familiar three-contact jack symbol.
jack=native('Connector_Audio','AudioJack3');jack[1]='Jack_SJ1_2533_TRS'
for sub in children(jack,'symbol'):
    sub[1]=str(sub[1]).replace('AudioJack3','Jack_SJ1_2533_TRS')
    for pin in children(sub,'pin'):
        old=str(child(pin,'number')[1]);assert old in ['S','T','R']
        child(pin,'number')[1]={'S':'1','T':'2','R':'3'}[old]
        # The native jack glyph uses hidden (~) pin names. Keep the glyph
        # readable; the explicit numeric map is printed in the sheet notes.
        child(pin,'name')[1]='~'
output=Sheet(PROJECT,'headphone','TRS 2.5mm headphone connector / SJ1-2533',{'Jack_SJ1_2533_TRS':jack})
output.add('J201','Hyottoko:Jack_SJ1_2533_TRS','SJ1-2533-SMT-TR',111.76,81.28,
    {'1':'HP_RETURN','2':'HP_L','3':'HP_R'},'Hyottoko:Jack_2.5mm_SJ1-2533-SMT-TR_Current_DRAFT',
    'SJ1-2533-SMT-TR','ChipDip8063979940 qty1 documented; PCN/current nominal STEP reviewed; mounting not qualified',
    datasheet='https://www.sameskydevices.com/product/resource/sj1-253x-smt.pdf')
for symbol in children(output.sch,'symbol'):
    for prop in children(symbol,'property'):
        if prop[1] in ['Reference','Value']:child(prop,'at')[1:3]=[99.06,60.96 if prop[1]=='Reference' else 63.5]
output.note('Ordinary stereo TRS: 1 sleeve/common, 2 tip/left, 3 ring/right. Not balanced TRRS.',30.48,132.08)
output.note('U201.HPL31 -> HP_L -> J201.2; U201.HPR33 -> HP_R -> J201.3. D201 is on the audio sheet.',30.48,142.24)
output.note('Return: J201.1 -> R201 0R -> GND; separate Kelvin U201.28 -> R202 -> HP_RETURN.',30.48,152.4)
output.note('No series output electrolytics: codec ground-centered charge-pump mode required. Load/ESD/PCB open.',30.48,162.56)
output.write(OUT/'headphone.kicad_sch')

inputs=[('power',ROOT/'hardware/pwm-draft/power.kicad_sch','Power and charging / reused PWM candidate'),
 ('controller',BASE/'controller/hyottoko-stm32-core.kicad_sch','STM32L496 core and clock'),
 ('audio',ROOT/'hardware/blocks/audio/hyottoko-audio.kicad_sch','Codec and headphone analog supply'),
 ('storage_controls',ROOT/'hardware/pwm-draft/storage_controls.kicad_sch','microSD and five keys / LED'),
 ('temperature_guard',ROOT/'hardware/pwm-draft/temperature_guard.kicad_sch','Independent charge temperature guard'),
 ('monitor',OUT/'monitor.kicad_sch','Battery sense and charge status'),
 ('headphone',OUT/'headphone.kicad_sch','TRS 2.5mm headphone output')]
expected={}
def drop_components(sch,refs,namespace):
    ids={str(uuid.uuid5(uuid.NAMESPACE_URL,namespace+ref+suffix)) for ref in refs
         for suffix in ['','wire1','label1','wire2','label2']}
    sch[:]=[n for n in sch if not(isinstance(n,list) and child(n,'uuid') and str(child(n,'uuid')[1]) in ids)]

for page,(key,path,title) in enumerate(inputs,2):
    text=path.read_text()
    if path.parent==OUT:
        sources[key]=dict(generated_by=str(Path(__file__).relative_to(ROOT)),
            builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    else:sources[key]=dict(path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(text.encode()).hexdigest())
    sch=loads(text);child(sch,'uuid')[1]=uid(key)
    mapping={};removed=set()
    if key=='controller':
        removed={'FLG101','FLG102'};drop_components(sch,removed,'hyottoko/hyottoko-stm32-core/core/')
        mapping=aliases
        parts=core
    elif key=='audio':
        removed={'#FLG201','#FLG202','R203','R205','R206'}
        drop_components(sch,removed,'hyottoko/audio-block/')
        parts=audio
        for note in children(sch,'text'):
            if str(note[1]).startswith('I2C control'):
                note[1]='I2C 0x18; SAI slave, BCLK PLL. I2C/reset pull resistors are on the STM32 sheet.\nMCLK/SCLK GND; ADC/MIC disabled. Ground-centered charge pump; muted startup required.\nHP_RETURN / HP_SENSE connect to the jack sheet. ESD and headphone load remain unqualified.'
                child(note,'at')[1:3]=[30.48,200.66]
            else:child(note,'at')[1:3]=[180.34,248.92]
    elif key in ['power','storage_controls','temperature_guard']:
        parts=[p for p in legacy if p['sheet']==key]
        if key=='storage_controls':mapping=storage_alias
    else:parts=monitor.parts if key=='monitor' else output.parts
    # Global labels are the intentional cross-sheet connections.
    for label in children(sch,'global_label'):
        label[1]=mapping.get(str(label[1]),label[1])
        # Normalize older vertical label boxes without moving pin endpoints.
        at=child(label,'at');angle=int(at[3])
        if key in ['power','storage_controls','temperature_guard']:
            at[3]=0 if angle==0 else 180
            fx=child(label,'effects');fx[:]=[n for n in fx if not(isinstance(n,list) and n and n[0]=='justify')]
            fx.append([A('justify'),A('right' if angle==0 else 'left')])
    for note in children(sch,'text'):
        if key=='controller':note[1]=str(note[1]).replace('Other sheets and firmware pending.','System sheets integrated; firmware pending.')
        note[1]=str(note[1]).replace('Debounce in firmware; long PLAY press enters pairing.\nDo not select the first discovered Bluetooth device if multiple candidates exist.',
                    'Five active-low keys. Debounce and PLAY/PAUSE in STM32 firmware; no Bluetooth actions.')
        note[1]=str(note[1]).replace('GPIO assignments are defined in controller sheet and connectivity.json.',
                    'MCU assignment: STM32 controller sheet; series resistors remain on SD SCK/MOSI.')
    present=set()
    for symbol in children(sch,'symbol'):
        props={p[1]:p for p in children(symbol,'property')};ref=str(props['Reference'][2]);present.add(ref)
        assert ref not in references,ref;references.add(ref)
        for project in children(child(symbol,'instances'),'project'):
            project[1]=PROJECT
            for instance in children(project,'path'):instance[1]='/'+root_id+'/'+uid(key)
        if not ref.startswith('#') and str(child(symbol,'in_bom')[1])=='yes':
            rows.append(dict(Reference=ref,Value=props['Value'][2],MPN=props.get('MPN',['','',''])[2],
                Footprint=props.get('Footprint',['','',''])[2],Qualification=props.get('Qualification',['','',''])[2],
                sheet=key,on_board=str(child(symbol,'on_board')[1])))
    for part in parts:
        ref=part['reference']
        if ref in removed:continue
        assert ref in present,('Expected source component missing',key,ref)
        expected[ref]=dict(sheet=key,pins={p:mapping.get(net,net) for p,net in part['pins'].items()})
    assert present=={p['reference'] for p in parts if p['reference'] not in removed},(key,present)
    titleblock=child(sch,'title_block');child(titleblock,'title')[1]=title
    child(titleblock,'date')[1]='2026-10-22';child(titleblock,'rev')[1]='STM32-system-01'
    comment=next((n for n in children(titleblock,'comment') if str(n[1])=='1'),None)
    if comment:comment[2]='Integrated draft: battery, power budget, PCB, firmware and ESD qualification open'
    sch[:]=[n for n in sch if not(isinstance(n,list) and n and n[0]=='sheet_instances')]
    (OUT/(key+'.kicad_sch')).write_text(dumps(sch)+'\n')

root=form(f'(kicad_sch (version 20260306) (generator "hyottoko-stm32-system") (uuid "{root_id}") (paper "A3") (title_block (title "STM32 wired player / integrated circuit draft") (date "2026-10-22") (rev "STM32-system-01") (company "Hyottoko / ENGINEERING DRAFT")) (lib_symbols))')
def note(text,x,y):root.append(form(f'(text {json.dumps(text)} (at {x} {y} 0) (effects (font (size 1.2 1.2)) (justify left)) (uuid "{uid(text)}"))'))
note('STM32L496 + microSD + TLV320AIC3206 + TRS 2.5mm. USB-C charge only; no Bluetooth.',30.48,25.4)
note('86 x 54.7 x 4.9mm fully closed printed case. Circuit draft; no new PCB or fabrication release.',30.48,33.02)
for i,(key,path,title) in enumerate(inputs):
    x=35+(i%2)*190;y=52+(i//2)*48
    root.append(form(f'(sheet (at {x} {y}) (size 145 29) (stroke (width 0) (type default)) (fill (color 0 0 0 0)) (uuid "{uid(key)}") (property "Sheetname" {json.dumps(title)} (at {x} {y-2} 0) (effects (font (size 1.1 1.1)) (justify left))) (property "Sheetfile" "{key}.kicad_sch" (at {x} {y+32} 0) (effects (font (size 1.1 1.1)) (justify left))) (instances (project "{PROJECT}" (path "/{root_id}" (page "{i+2}")))))'))
    descriptions={
        'power':'USB-C -> BQ24074 -> VSYS -> TPS63031 -> 3V3\nProtected pack MPN and new load budget open',
        'controller':'STM32L496RET6; 22.5792MHz active oscillator\nSAI / I2C / SPI / GPIO; 79.0272MHz nominal CPU',
        'audio':'TLV320AIC3206 + 1.8V LDO + charge pump + TVS\nI2S slave; ground-centered headphone outputs',
        'storage_controls':'Hirose DM3D-SF; SPI source resistors\nFive active-low keys, RC filters, status LED',
        'temperature_guard':'NTC / LM4040 / TLV6710 / supervisor / logic\nAutonomous charge inhibit through BQ24074 CE',
        'monitor':'Switched 100k/100k battery divider, 100n filter\n3V3 pull-ups for charger open-drain status',
        'headphone':'SJ1-2533-SMT-TR: sleeve1, left2, right3\nSeparate common / Kelvin return; no Bluetooth'}
    note(descriptions[key],x+5,y+10)
note('Open: PB12/PB13 guard interface levels, new power budget / battery, firmware, full PCB / assembly.',30.48,244.0)
note('Power source sheets retained as candidates. Their former ESP32 load budget is not a STM32 result.',30.48,251.0)
root.extend([form('(sheet_instances (path "/" (page "1")))'),form('(embedded_fonts no)')])
(OUT/(PROJECT+'.kicad_sch')).write_text(dumps(root)+'\n')
if not (OUT/(PROJECT+'.kicad_pro')).exists():(OUT/(PROJECT+'.kicad_pro')).write_text('{}\n')
lib=OUT/'libraries';fps=lib/'Hyottoko.pretty';fps.mkdir(parents=True,exist_ok=True)
custom={}
for path in [ROOT/'hardware/pwm-draft/libraries/Hyottoko.kicad_sym',ROOT/'hardware/blocks/audio/libraries/Hyottoko.kicad_sym']:
    for symbol in children(loads(path.read_text()),'symbol'):
        name=str(symbol[1]);assert name not in custom,name;custom[name]=symbol
custom['Jack_SJ1_2533_TRS']=jack
(lib/'Hyottoko.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),form('(version 20251024)'),form('(generator "hyottoko-stm32-system")'),*custom.values()])+'\n')
for folder in [ROOT/'hardware/pwm-draft/libraries/Hyottoko.pretty',ROOT/'hardware/blocks/audio/libraries/Hyottoko.pretty',BASE/'libraries/Hyottoko.pretty']:
    for path in folder.glob('*.kicad_mod'):
        # No ESP32 footprint is needed in the new player library.
        if 'ESP32' not in path.name:shutil.copy2(path,fps/path.name)
shutil.copytree(ROOT/'hardware/pwm-draft/libraries/HyottokoAlps.pretty',lib/'HyottokoAlps.pretty',dirs_exist_ok=True)
(lib/'models').mkdir(exist_ok=True)
shutil.copy2(BASE/'libraries/models/SJ1-2533-SMT-TR-oriented.step',lib/'models/SJ1-2533-SMT-TR-oriented.step')
for kind in ['fp','sym']:
    uri='${KIPRJMOD}/libraries/'+('Hyottoko.pretty' if kind=='fp' else 'Hyottoko.kicad_sym')
    extra=' (lib (name "HyottokoAlps") (type "KiCad") (uri "${KIPRJMOD}/libraries/HyottokoAlps.pretty") (options "") (descr "Audited ALPS button candidate"))' if kind=='fp' else ''
    (OUT/(kind+'-lib-table')).write_text(f'({kind}_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "{uri}") (options "") (descr "Integrated STM32 wired draft")){extra})\n')
with (OUT/'bom-draft.csv').open('w') as f:
    writer=csv.DictWriter(f,fieldnames=['Reference','Value','MPN','Footprint','Qualification','sheet','on_board']);writer.writeheader();writer.writerows(rows)
report=dict(status='INTEGRATED_STM32_CIRCUIT_DRAFT_WRITTEN',design_ready=False,PCB_created=False,
    functional_sheets=len(inputs),symbols=len(references),BOM_rows=len(rows),sources=sources,
    expected_components=expected,removed_audio_parts=['R203','R205','R206'],
    net_aliases=dict(core=aliases,storage=storage_alias,battery_sense=sense_alias),
    open_interfaces=['TEMPERATURE_OK','CHARGE_INHIBIT'],
    limits=['No battery selected, no new load qualification or new PCB',
            'Source sheets and their open analog, charging, ESD and mechanical qualifications remain applicable',
            'MCU guard telemetry/inhibit interfaces intentionally not tied to VBUS/2.5V guard outputs',
            'No source-sheet ERC or old PCB results are reused as proof of the new system'],
    source_sha256={str(Path(__file__).relative_to(ROOT)):hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
(OUT/'composition.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','functional_sheets','symbols','BOM_rows']},indent=2))
