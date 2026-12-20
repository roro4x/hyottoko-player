"""Tie implemented source, checks and linked image together, with scope limits."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/reports'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
reports=['sample-rate-check.json','sample-rate-target.json','audio-source-host-check.json','bluetooth-build.json',
 'playback-resume-check.json','bt-pcm-check.json','audio-output-check.json','bluetooth-stack-frames.json','battery-monitor-check.json']
paths=[]
for name in reports:
 p=OUT/name;r=json.loads(p.read_text());paths.append(p)
 for rel,value in r['source_sha256'].items():
  path=ROOT/rel;assert sha(path)==value,(name,rel);paths.append(path)
budget_path=ROOT/'hardware/rev-c/reports/battery-measurement-budget.json'
budget=json.loads(budget_path.read_text());assert budget['status']=='SWITCHED_DIVIDER_NETS_AND_PASSIVE_SCENARIO_PASS';paths.append(budget_path)
for rel,value in budget['source_sha256'].items():
 path=ROOT/rel;assert sha(path)==value,('battery budget',rel);paths.append(path)
paths += [ROOT/'tools/esp-idf/components/esp_adc'/n for n in ['esp32/adc_cali_line_fitting.c','adc_oneshot.c','include/esp_adc/adc_cali_scheme.h','include/esp_adc/adc_oneshot.h']]
build=json.loads((OUT/'bluetooth-build.json').read_text())
for rel,info in build['artifacts'].items():
 p=ROOT/'firmware/artifacts/bluetooth-probe'/rel;assert sha(p)==info['sha256'];paths.append(p)
fixture=OUT/'bluetooth-fixture-compile.json';f=json.loads(fixture.read_text())
assert f['status']=='PASS' and f['audio_source_sha256']==sha(ROOT/'firmware/bluetooth/main/audio_source.c')
paths += [fixture,ROOT/'firmware/bluetooth/sample-rate.md',ROOT/'firmware/bluetooth/README.md',
 ROOT/'firmware/bluetooth/media-recovery.md',
 ROOT/'firmware/bluetooth/playback-resume.md',ROOT/'firmware/bluetooth/battery-monitor.md',
 ROOT/'scripts/render_sample_rate_check.py',Path(__file__),OUT/'sample-rate-check.png',OUT/'sample-rate-check.svg']
paths += [ROOT/'tools/esp-idf/components'/n for n in ['fatfs/vfs/vfs_fat_sdmmc.c','esp_driver_sdspi/src/sdspi_host.c','esp_driver_gpio/src/gpio.c']]
paths += list((ROOT/'firmware/reports/stack-usage').glob('*.su'))
report={'status':'AUDIO_PIPELINE_SOURCE_BUILD_CHECKS_MATCH','design_ready':False,'hardware_tested':False,
 'scope':'Source integrity across C signal/contracts tests, shimmed producer/media-fault tests and ESP32 build/ELF; not whole player simulation or realtime acceptance',
 'remaining':['Xtensa realtime under MP3+FIR+SBC and actual SD workload',
 'Exact heard position and disconnect/remount continuity; actual NVS power-cut and SD fault behavior unverified',
 'Complete PCB, qualified battery, closed printed case and system simulation'],
 'files_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
(OUT/'sample-rate-artifacts.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files_sha256']),'design_ready':False},indent=2))
