"""Compose Rev B from controller/audio blocks and audited reusable Rev A sheets.

No automatic legacy regeneration; only power and SD/control sheets are reused.
Old ESP32 controller is deliberately absent. This is a full circuit draft with
open procurement/mechanical/ESD items, not a fabrication release.
"""
from pathlib import Path
import copy,csv,json,shutil,uuid,hashlib
from sexp import Atom as A,child,children,loads,dumps
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/rev-b'
OUT.mkdir(parents=True,exist_ok=True)
PROJECT='hyottoko-wired-rev-b'
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/rev-b/'+s))
def form(s):return loads(s)
root_id=uid('root')
if not (OUT/(PROJECT+'.kicad_pro')).exists():(OUT/(PROJECT+'.kicad_pro')).write_text('{}\n')
inputs=[('power',ROOT/'hardware/rev-a/power.kicad_sch','Main power / charge / 3.3V'),
 ('controller',ROOT/'hardware/blocks/controller/hyottoko-controller.kicad_sch','RP2354A / core power / clock'),
 ('audio',ROOT/'hardware/blocks/audio/hyottoko-audio.kicad_sch','Codec / audio power'),
 ('storage_controls',ROOT/'hardware/rev-a/storage_controls.kicad_sch','microSD / controls / indication')]
sources={};bom=[];all_refs=set()
def remove_flags(sch,refs,namespace):
    def oldid(s):return str(uuid.uuid5(uuid.NAMESPACE_URL,namespace+s))
    ids=set()
    for ref in refs:
        ids.update(oldid(ref+suffix) for suffix in ['', 'wire1','label1'])
    sch[:]=[x for x in sch if not(isinstance(x,list) and child(x,'uuid') and str(child(x,'uuid')[1]) in ids)]
for page,(key,path,title) in enumerate(inputs,2):
    sch=loads(path.read_text());child(sch,'uuid')[1]=uid(key)
    if key=='controller':remove_flags(sch,['#FLG101','#FLG102'],'hyottoko/hyottoko-controller/controller/')
    if key=='audio':remove_flags(sch,['#FLG201','#FLG202'],'hyottoko/audio-block/')
    if key=='storage_controls':
        for t in children(sch,'text'):
            t[1]=t[1].replace('GPIO assignments are defined in controller sheet and connectivity.json.','GPIO assignment source: config/wired-pinmap.json.').replace('Debounce in firmware; long PLAY press enters pairing.\nDo not select the first discovered Bluetooth device if multiple candidates exist.','Debounce in firmware. Five active-low keys; no Bluetooth actions.')
    if key=='power':
        for t in children(sch,'text'):
            if str(t[1]).startswith('DRAFT: USB protection'):child(t,'at')[1:3]=[245,240]
    for sym in children(sch,'symbol'):
        props={p[1]:p for p in children(sym,'property')};ref=props['Reference'][2]
        assert ref not in all_refs,('Duplicate reference',ref);all_refs.add(ref)
        if key=='storage_controls' and ref=='SW5':props['Value'][2]='PLAY / PAUSE / MPN OPEN'
        if (key=='storage_controls' and (ref.startswith('SW') or ref=='D1')) or (key=='power' and ref=='SW1'):
            at=child(sym,'at');x=float(at[1]);y=float(at[2])
            child(props['Reference'],'at')[1:3]=[round(x-5.08,4),round(y-10.16,4)]
            child(props['Value'],'at')[1:3]=[round(x-5.08,4),round(y-7.62,4)]
        if key=='power' and ref=='J1':
            props['Value'][2]='USB4500-03-0-A / CHARGE ONLY'
            props['MPN'][2]='USB4500-03-0-A'
            props['Footprint'][2]='Hyottoko:USB_C_GCT_USB4500_16P_MidMount_DRAFT'
            props['Qualification'][2]='Candidate land pattern; PCB cutout and closed-case fit NOT qualified'
        instances=child(sym,'instances')
        if instances:
            for project in children(instances,'project'):
                project[1]=PROJECT
                for p in children(project,'path'):p[1]='/'+root_id+'/'+uid(key)
        if not ref.startswith('#') and (not child(sym,'in_bom') or str(child(sym,'in_bom')[1])!='no'):
            row={k:props.get(k,[None,None,''])[2] for k in ['Reference','Value','MPN','Footprint','Qualification']};row['sheet']=key;bom.append(row)
    # Legacy generator omitted justification. Normalize its labels so text and
    # label boxes stay aligned, without changing any electrical coordinates.
    if key in ['power','storage_controls']:
        for lab in children(sch,'global_label'):
            at=child(lab,'at');old=int(at[3]);at[3]=0 if old==0 else 180
            fx=child(lab,'effects');fx[:]=[x for x in fx if not(isinstance(x,list) and x and x[0]=='justify')]
            fx.append([A('justify'),A('right' if old==0 else 'left')])
    ti=child(sch,'title_block')
    if ti:
        child(ti,'rev')[1]='B-system-draft-01'
        child(ti,'title')[1]=title
    # Standalone sheet_instances are replaced by root hierarchy instances.
    sch[:]=[x for x in sch if not(isinstance(x,list) and x and x[0]=='sheet_instances')]
    (OUT/(key+'.kicad_sch')).write_text(dumps(sch)+'\n')
    sources[key]={'file':str(path.relative_to(ROOT)),'scope':title,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}

root=form(f'(kicad_sch (version 20260306) (generator "hyottoko-wired-generator") (uuid "{root_id}") (paper "A3") (title_block (title "Hyottoko wired player / Rev B system draft") (date "2026-10-21") (rev "B-system-draft-01") (company "Hyottoko / NOT FOR FABRICATION")) (lib_symbols))')
def note(txt,x,y):root.append(form(f'(text {json.dumps(txt)} (at {x} {y} 0) (effects (font (size 1.5 1.5)) (justify left)) (uuid "{uid(txt)}"))'))
note('WIRED PLAYER: RP2354A + microSD + I2S codec + 3.5mm headphones\n86 x 54.7 x 4.9mm; fully enclosed PETG FDM required.\nSCHEMATIC REVIEW DRAFT. No PCB / enclosure fabrication release.',30,35)
for i,(key,path,title) in enumerate(inputs):
    x=35+(i%2)*190;y=75+(i//2)*65
    root.append(form(f'(sheet (at {x} {y}) (size 145 42) (stroke (width 0) (type default)) (fill (color 0 0 0 0)) (uuid "{uid(key)}") (property "Sheetname" {json.dumps(title)} (at {x} {y-2} 0) (effects (font (size 1.27 1.27)) (justify left))) (property "Sheetfile" "{key}.kicad_sch" (at {x} {y+44} 0) (effects (font (size 1.27 1.27)) (justify left))) (instances (project "{PROJECT}" (path "/{root_id}" (page "{i+2}")))))'))
note('Open release gates:\n- Headphone jack / TVS board qualification and USB power protection\n- Battery pack + protection + NTC; physical buttons and switch\n- Exact passive MPNs, RF unit procurement, full power budget\n- Firmware PCM/SD integration, real board bring-up and measurements\n- 4-layer PCB routing and fully enclosed 4.9mm printed case\nUSB-C: charging only. Internal programming fixture: SWD / UART / ROM USB.',30,215)
root.append(form('(sheet_instances (path "/" (page "1")))'));root.append(form('(embedded_fonts no)'))
(OUT/(PROJECT+'.kicad_sch')).write_text(dumps(root)+'\n')
with (OUT/'bom-draft.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=['Reference','Value','MPN','Footprint','Qualification','sheet']);w.writeheader();w.writerows(bom)
usb_fp=ROOT/'hardware/blocks/usb/libraries/Hyottoko.pretty/USB_C_GCT_USB4500_16P_MidMount_DRAFT.kicad_mod'
assert usb_fp.exists(),'Run scripts/build_usb_footprint.py before composing Rev B'
(OUT/'composition.json').write_text(json.dumps({'status':'system schematic review draft, not fabrication release','sources':sources,'candidate_footprints':{'J1':{'file':str(usb_fp.relative_to(ROOT)),'sha256':hashlib.sha256(usb_fp.read_bytes()).hexdigest(),'qualification':'Contact lands only; PCB cutout not qualified'}},'physical_bom_rows':len(bom),'all_symbol_references':sorted(all_refs)},indent=2)+'\n')
libdir=OUT/'libraries';fpdir=libdir/'Hyottoko.pretty';fpdir.mkdir(parents=True,exist_ok=True)
symbols=[]
for p in [ROOT/'hardware/blocks/controller/libraries/Hyottoko.kicad_sym',ROOT/'hardware/blocks/audio/libraries/Hyottoko.kicad_sym',ROOT/'hardware/rev-a/libraries/Hyottoko.kicad_sym']:
    symbols.extend(children(loads(p.read_text()),'symbol'))
assert len({s[1] for s in symbols})==len(symbols)
(libdir/'Hyottoko.kicad_sym').write_text(dumps([A('kicad_symbol_lib'),form('(version 20251024)'),form('(generator "hyottoko-wired-generator")')]+symbols)+'\n')
for folder in [ROOT/'hardware/blocks/controller/libraries/Hyottoko.pretty',ROOT/'hardware/blocks/audio/libraries/Hyottoko.pretty',ROOT/'hardware/blocks/usb/libraries/Hyottoko.pretty']:
    for p in folder.glob('*.kicad_mod'):shutil.copyfile(p,fpdir/p.name)
shutil.copyfile(ROOT/'hardware/rev-a/libraries/Hyottoko.pretty/L_Coilcraft_LPS3015.kicad_mod',fpdir/'L_Coilcraft_LPS3015.kicad_mod')
shutil.copyfile(ROOT/'hardware/blocks/controller/libraries/LICENSE-RaspberryPi.txt',libdir/'LICENSE-RaspberryPi.txt')
for kind in ['sym','fp']:
    uri='${KIPRJMOD}/libraries/Hyottoko.kicad_sym' if kind=='sym' else '${KIPRJMOD}/libraries/Hyottoko.pretty'
    (OUT/(kind+'-lib-table')).write_text(f'({kind}_lib_table (lib (name "Hyottoko") (type "KiCad") (uri "{uri}") (options "") (descr "Wired review project libraries")))\n')
print(f'Composed wired Rev B: 4 functional sheets, {len(bom)} BOM rows; open release gates retained.')
