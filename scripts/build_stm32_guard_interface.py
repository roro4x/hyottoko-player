"""Add a hardware-gated MCU inhibit and isolated 2.5V -> 3.3V telemetry."""
from pathlib import Path
import csv,json,shutil,hashlib
from native_schematic import Sheet,form
from sexp import loads,dumps,children,child

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/stm32-jack25/system-passives'
OUT=BASE.with_name('system-guard')
PROJECT='hyottoko-stm32-wired'
SOURCES=ROOT/'docs/research/sources/stm32-guard-interface-2026-10-22'

def main():
    OUT.mkdir(exist_ok=True)
    for p in BASE.glob('*.kicad_sch'):shutil.copy2(p,OUT/p.name)
    for name in ['hyottoko-stm32-wired.kicad_pro','fp-lib-table','sym-lib-table','assembly-supplement.csv']:
        shutil.copy2(BASE/name,OUT/name)
    shutil.copytree(BASE/'libraries',OUT/'libraries',dirs_exist_ok=True)
    sheet=Sheet(PROJECT,'guard_interface','STM32 / autonomous charge guard interface')
    gate=sheet.add('U905','74xGxx:74LVC1G97','SN74LVC1G97DBVR',114.3,73.66,
                  {'1':'TEMP_READY_FAST','2':'GND','3':'GND','4':'GUARD_CHARGE_ALLOWED',
                   '5':'TEMP_REF','6':'CHARGE_INHIBIT'},'Hyottoko:TI_DBV0006A',
                  'SN74LVC1G97DBVR','TI SCES416N Fig6; ChipDip9001599904 qty1 28RUB checked2026-10-22; startup/layout open',
                  datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf')
    sheet.add('U906','Logic_LevelTranslator:SN74LVC1T45DBV','SN74LVC1T45DBVR',114.3,157.48,
              {'1':'TEMP_REF','2':'GND','3':'TEMP_READY_FAST','4':'TEMPERATURE_OK',
               '5':'TEMP_REF','6':'+3V3'},'Hyottoko:TI_DBV0006A','SN74LVC1T45DBVR',
              'TI SCES515N; DIR=VCCA, A-to-B; ChipDip9000041242 qty1 28RUB checked2026-10-22; physical qualification open',
              datasheet='https://www.ti.com/lit/ds/symlink/sn74lvc1t45.pdf')
    resistors=json.loads((ROOT/'docs/research/sources/chipdip-resistors.json').read_text())
    rdoc=resistors['datasheet']['url']
    for ref,mpn,value,x,y,pins in [
        ('R910','RC0603FR-0710KL','10k / inhibit default LOW',213.36,73.66,{'1':'CHARGE_INHIBIT','2':'GND'}),
        ('R911','RC0603FR-0747KL','47k / telemetry default LOW',213.36,157.48,{'1':'TEMPERATURE_OK','2':'GND'})]:
        offer=next(r for r in resistors['offers'] if r['mpn']==mpn)
        sheet.add(ref,'Device:R',value,x,y,pins,'Resistor_SMD:R_0603_1608Metric',mpn,
                  'Existing exact candidate; ChipDip'+offer['sku']+' checked2026-10-21; no new stock check',datasheet=rdoc)
    for ref,x,y,rail in [('C906',287.02,73.66,'TEMP_REF'),('C907',287.02,137.16,'TEMP_REF'),('C908',287.02,177.8,'+3V3')]:
        sheet.add(ref,'Device:C','100n 16V X7R',x,y,{'1':rail,'2':'GND'},
                  'Capacitor_SMD:C_0603_1608Metric','GRM188R71C104KA01D',
                  'Existing Murata candidate; ChipDip9000121487 checked2026-10-21; effective capacitance/layout open',
                  datasheet='https://static.chipdip.ru/lib/893/DOC031893303.pdf')
    sheet.note('U905: Y = TEMP_READY_FAST AND NOT CHARGE_INHIBIT. In0 pin3 is tied to GND.\nU903 remains the final open-drain CE driver. MCU cannot override a bad hardware temperature window.',30.48,25.4)
    sheet.note('PB13 is active HIGH inhibit; R910 defaults LOW when MCU is off/reset.\nNormal-running firmware must assert inhibit; charging during playback remains unqualified.',30.48,106.68)
    sheet.note('U906 DIR pin5 = VCCA. VCCA=TEMP_REF; VCCB=3V3. A pin3 -> B pin4 / PB12.\nEither supply at GND isolates both ports; R911 pulls telemetry LOW. Raw temperature state is independent of MCU inhibit.',30.48,213.36)
    sheet.note('DC logic, leakage and reference-current scenarios are documented separately.\nPartial rails, startup transients, temperature lag and full battery/USB qualification remain open.',30.48,233.68)
    for symbol in children(sheet.sch,'symbol'):
        properties={p[1]:p for p in children(symbol,'property')}
        ref=properties['Reference'][2]
        if ref in ['U905','U906']:
            ypos=50.8 if ref=='U905' else 132.08
            for name,dy in [('Reference',0),('Value',2.54)]:
                child(properties[name],'at')[1:3]=[132.08,ypos+dy]
    # Adjacent VCCA/VCCB pins need vertical labels to remain legible.
    for label in children(sheet.sch,'global_label'):
        at=child(label,'at')
        if label[1] in ['TEMP_REF','+3V3'] and 105<float(at[1])<122 and 138<float(at[2])<150:
            at[3]=90
    sheet.write(OUT/'guard_interface.kicad_sch')
    # Add the new child to the existing hierarchy without changing parent IDs.
    root=loads((OUT/(PROJECT+'.kicad_sch')).read_text());rootid=child(root,'uuid')[1]
    sid=sheet.uid('root');x,y=225,196
    root.append(form(f'(sheet (at {x} {y}) (size 145 29) (stroke (width 0) (type default)) (fill (color 0 0 0 0)) (uuid "{sid}") (property "Sheetname" "MCU / guard interface" (at {x} {y-2} 0) (effects (font (size 1.1 1.1)) (justify left))) (property "Sheetfile" "guard_interface.kicad_sch" (at {x} {y+32} 0) (effects (font (size 1.1 1.1)) (justify left))) (instances (project "{PROJECT}" (path "/{rootid}" (page "9")))))'))
    overview=json.dumps('Schmitt hardware permit + MCU inhibit\nDual-supply isolation for temperature telemetry')
    root.append(form(f'(text {overview} (at 230 206 0) (effects (font (size 1.2 1.2)) (justify left)) (uuid "{sheet.uid("overview")}"))'))
    (OUT/(PROJECT+'.kicad_sch')).write_text(dumps(root)+'\n')
    for path in OUT.glob('*.kicad_sch'):
        sch=loads(path.read_text());title=child(sch,'title_block')
        if title:
            child(title,'rev')[1]='STM32-guard-03';child(title,'date')[1]='2026-10-22'
        if path.stem=='temperature_guard':
            # Rewire the one signal of the final CE inverter. The old direct
            # label occurs once on this sheet; preserve the upstream fast net.
            count=0
            u903=next(s for s in children(sch,'symbol') if any(p[1]=='Reference' and p[2]=='U903' for p in children(s,'property')))
            libid=child(u903,'lib_id')[1];ls=next(s for s in children(child(sch,'lib_symbols'),'symbol') if s[1]==libid)
            pin=next(p for sub in children(ls,'symbol') for p in children(sub,'pin') if child(p,'number')[1]=='2')
            at=child(u903,'at');pa=child(pin,'at');endpoint=(round(float(at[1])+float(pa[1])-5.08,4),round(float(at[2])-float(pa[2]),4))
            for label in children(sch,'global_label'):
                la=child(label,'at')
                if label[1]=='TEMP_READY_FAST' and (float(la[1]),float(la[2]))==endpoint:
                    label[1]='GUARD_CHARGE_ALLOWED';count+=1
            assert count==1,(count,endpoint)
        for note in children(sch,'text'):
            if 'PB12 TEMPERATURE_OK and PB13 CHARGE_INHIBIT remain unjoined' in str(note[1]):
                note[1]='PB12 temperature telemetry uses dual-supply isolation; PB13 inhibit is hardware-gated on the interface sheet.'
            elif str(note[1]).startswith('Open: PB12/PB13 guard interface levels,'):
                note[1]='Open: total power / battery, startup, firmware, full PCB / assembly and ESD qualification.'
        if path.stem=='guard_interface':
            for sym in children(sch,'symbol'):
                ref=next(p[2] for p in children(sym,'property') if p[1]=='Reference')
                child(sym,'instances')[:]=form(f'(instances (project "{PROJECT}" (path "/{rootid}/{sid}" (reference "{ref}") (unit 1))))')
            sch[:]=[n for n in sch if not(isinstance(n,list) and n and n[0]=='sheet_instances')]
        path.write_text(dumps(sch)+'\n')
    rows=list(csv.DictReader((BASE/'bom-draft.csv').open()))
    for p in sheet.parts:rows.append(dict(Reference=p['reference'],Value=p['value'],MPN=p['mpn'],Footprint=p['footprint'],Qualification=p['qualification'],sheet='guard_interface',on_board='yes'))
    with (OUT/'bom-draft.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    composition=json.loads((BASE/'composition.json').read_text())
    composition.update(status='STM32_GUARD_INTERFACE_DRAFT',parent=str(BASE.relative_to(ROOT)),functional_sheets=8,BOM_rows=len(rows),open_interfaces=[])
    composition['expected_components']['U903']['pins']['2']='GUARD_CHARGE_ALLOWED'
    for p in sheet.parts:composition['expected_components'][p['reference']]=dict(sheet='guard_interface',pins=p['pins'])
    composition['symbols']=len(composition['expected_components'])
    composition['revision_sources']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),BASE/'composition.json',BASE/'system.net']}
    composition['limits']=['No new PCB, battery or full startup qualification','Hardware permits charging without powered MCU; GPIO inhibit can only block the hardware permit','VCC isolation applies to grounded/off rails; complete intermediate-rail analog behavior remains open']
    (OUT/'composition.json').write_text(json.dumps(composition,indent=2)+'\n')
    print(json.dumps(dict(new_components=len(sheet.parts),BOM_rows=len(rows),functional_sheets=8)))

if __name__=='__main__':main()
