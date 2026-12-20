"""Validate and freeze controls artifacts, leaving historical revisions intact."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/artifacts/stm32-wired-controls'
DEST=ROOT/'docs/research/sources/stm32-controls-2026-10-22'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text())
def save(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    build=load(OUT/'build-report.json');arm=load(OUT/'emulation-report.json')
    assert build['status']=='LINKED_STM32_CONTROLS_IMAGE_BUILD_PASS'
    assert arm['status']=='LINKED_ARM_CONTROLS_MODEL_PASS' and len(arm['cases'])==3
    assert all(c['result']=='PASS' for c in arm['cases'])
    for record in [build,arm]:
        for path,expected in record['sha256'].items():assert digest(ROOT/path)==expected,path
    for name in ['ui-host-check.txt','playlist-host-check.txt','playlist-limits-host-check.txt']:
        assert 'PASS' in (OUT/name).read_text()
    parents=[]
    for name in ['playback','fatfs','sd','pcm','guard-interface']:
        path=ROOT/f'docs/research/sources/stm32-{name}-2026-10-22/artifact-manifest.json'
        records=load(path)['files']
        if isinstance(records,dict):records=[dict(path=p,sha256=h) for p,h in records.items()]
        for r in records:assert digest(ROOT/r['path'])==r['sha256'],r['path']
        parents.append(dict(manifest=str(path.relative_to(ROOT)),files=len(records),status='PASS'))
    pins={p['port']:p for p in load(ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json')['assignments']}
    for port,pin,net in [('PC6','37','BTN_PLAY_N'),('PC7','38','BTN_PREV_N'),('PC8','39','BTN_NEXT_N'),
                         ('PC9','40','BTN_VOL_UP_N'),('PC10','51','BTN_VOL_DOWN_N'),('PC11','52','STATUS_LED_CONTROL')]:
        assert pins[port]['pin']==pin and pins[port]['net']==net
    save(DEST/'source-index.json',dict(checked_on='2026-10-22',sources=[
        dict(title='ST STM32L496xx SRAM organization',url='https://www.st.com/resource/en/datasheet/stm32l496re.pdf',
             method='Indexed primary-document section checked:256KiB SRAM1,64KiB SRAM2 at0x10000000; not full new datasheet audit'),
        dict(title='ST RM0351 SRAM2 parity',url='https://www.st.com/resource/en/reference_manual/dm00083560.pdf',
             method='Indexed primary-document section checked:parity computed/stored on SRAM2 write; physical parity not simulated'),
        dict(title='Existing pinned vendor startup',path='firmware/stm32-wired/boot/vendor/st/startup_stm32l496xx.s',
             observation='Clears SRAM1 BSS only; controls initializes separate SRAM2 section explicitly'),
        dict(title='Previous frozen software playback',path='docs/research/sources/stm32-playback-2026-10-22/artifact-manifest.json')]))
    first=arm['cases'][0]
    save(DEST/'validation.json',dict(status='STM32_CONTROLS_VALIDATION_PASS',parent_integrity=parents,
        image_bytes=build['image_bytes'],image_sha256=build['image_sha256'],ARM_cases=3,
        PCM_pause_resume_words=first['PCM_words'],max_PCM_error_LSB=first['max_abs_error'],
        SRAM2_initialized_words=first['SRAM2_initialized_words'],observed_stack_bytes=first['observed_stack_bytes'],
        stack_reserve_bytes=32768,SRAM1_static_bytes=167960,SRAM2_bytes=65536,
        full_player=False,hardware_executed=False,physical_WCET_proven=False,goal_complete=False))
    paths=[Path(__file__),*DEST.glob('*.json'),ROOT/'docs/research/stm32-controls-2026-10-22.md',
           *[ROOT/p for p in arm['sha256']],*OUT.iterdir(),* (ROOT/'firmware/stm32-wired/controls').iterdir()]
    paths=sorted(set(p for p in paths if p.is_file() and p.name!='artifact-manifest.json'))
    records=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=digest(p)) for p in paths]
    save(DEST/'artifact-manifest.json',dict(scope='Wired STM32 controls/playlist/pause software layer; not complete prototype',files=records))
    print(json.dumps(dict(status='PASS',files=len(records),parent_manifests=len(parents)),indent=2))
