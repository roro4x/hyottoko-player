"""Verify input integrity, historical freezes and recovery execution evidence."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/artifacts/stm32-wired-recovery'
DEST=ROOT/'docs/research/sources/stm32-recovery-2026-10-22'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text())
def save(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    build=load(OUT/'build-report.json');arm=load(OUT/'emulation-report.json')
    assert build['status']=='LINKED_STM32_RECOVERY_IMAGE_BUILD_PASS'
    assert arm['status']=='LINKED_ARM_RECOVERY_MODEL_PASS' and len(arm['cases'])==7
    assert all(c['result']=='PASS' for c in arm['cases'])
    for record in [build,arm]:
        for path,expected in record['sha256'].items():assert digest(ROOT/path)==expected,path
    for name in ['ui-host-check.txt','playlist-host-check.txt','playlist-limits-host-check.txt']:
        assert 'PASS' in (OUT/name).read_text()
    parents=[]
    for name in ['controls','playback','fatfs','sd','pcm','guard-interface']:
        path=ROOT/f'docs/research/sources/stm32-{name}-2026-10-22/artifact-manifest.json'
        records=load(path)['files']
        if isinstance(records,dict):records=[dict(path=p,sha256=h) for p,h in records.items()]
        for r in records:assert digest(ROOT/r['path'])==r['sha256'],r['path']
        parents.append(dict(manifest=str(path.relative_to(ROOT)),files=len(records),status='PASS'))
    fat=ROOT/'firmware/stm32-wired/fatfs/vendor/ff.c'
    save(DEST/'source-index.json',dict(checked_on='2026-10-22',sources=[
        dict(title='Pinned patched FatFs source',path=str(fat.relative_to(ROOT)),sha256=digest(fat),
             observations=['f_mount unregister invalidates old filesystem object',
                           'validate checks filesystem type and mount id',
                           'f_read byte count and FIL offset can advance before a later I/O failure']),
        dict(title='Existing audio_file callback contract',path='firmware/stm32-wired/playback/audio_file.c',
             observation='False read callback sets AF_IO without increasing input.have'),
        dict(title='Frozen controls baseline',path='docs/research/sources/stm32-controls-2026-10-22/artifact-manifest.json'),
        dict(title='SD target physical card-detect input',path='firmware/stm32-wired/sd/sd_target.c',
             observation='PC4 input, active LOW; media state machine polls callback')]))
    pcm=[c for c in arm['cases'] if 'PCM_words' in c]
    crc=arm['cases'][4]
    assert len(pcm)==3 and max(c['max_abs_error'] for c in pcm)<=1
    assert len(crc['failed_read_bytes'])==2 and all(n>0 for n in crc['failed_read_bytes'])
    save(DEST/'validation.json',dict(status='STM32_RECOVERY_VALIDATION_PASS',previous_goal_turn='progress',
        parent_integrity=parents,image_bytes=build['image_bytes'],image_sha256=build['image_sha256'],
        ARM_cases=len(arm['cases']),complete_PCM_streams=len(pcm),max_PCM_error_LSB=1,
        failed_read_partial_bytes=crc['failed_read_bytes'],observed_stack_bytes=crc['observed_stack_bytes'],
        stack_reserve_bytes=32768,SRAM1_static_bytes=168512,SRAM2_bytes=65536,
        file_identity='path,size,head512/tail512 CRC32; sampled, not whole-file identity',
        full_player=False,hardware_executed=False,physical_WCET_proven=False,goal_complete=False))
    paths=[Path(__file__),*DEST.glob('*.json'),ROOT/'docs/research/stm32-recovery-2026-10-22.md',
           *[ROOT/p for p in arm['sha256']],*OUT.iterdir(),*(ROOT/'firmware/stm32-wired/recovery').iterdir()]
    paths=sorted(set(p for p in paths if p.is_file() and p.name!='artifact-manifest.json'))
    records=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=digest(p)) for p in paths]
    save(DEST/'artifact-manifest.json',dict(scope='Runtime RAM media recovery for wired STM32; not persistent resume or complete prototype',files=records))
    print(json.dumps(dict(status='PASS',files=len(records),parent_manifests=len(parents)),indent=2))
