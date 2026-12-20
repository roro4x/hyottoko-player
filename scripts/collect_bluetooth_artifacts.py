"""Collect a successful ESP32 probe build with source hashes and scope limits."""
from pathlib import Path
import subprocess,json,hashlib,shutil
r=Path(__file__).resolve().parents[1];b=r/'firmware/bluetooth/build'
out=r/'firmware/artifacts/bluetooth-probe';out.mkdir(parents=True,exist_ok=True)
flash=json.loads((b/'flasher_args.json').read_text())
files=['hyottoko_bt_probe.elf','hyottoko_bt_probe.bin','hyottoko_bt_probe.map',
 'bootloader/bootloader.bin','partition_table/partition-table.bin','flasher_args.json']
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
artifacts={}
for rel in files:
 src=b/rel;dst=out/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 artifacts[rel]={'bytes':src.stat().st_size,'sha256':digest(src)}
shutil.copyfile(r/'firmware/bluetooth/sdkconfig',out/'sdkconfig.txt')
paths=list((r/'firmware/bluetooth/main').glob('*.[ch]'))
paths += [r/'firmware/bluetooth/CMakeLists.txt',r/'firmware/bluetooth/main/CMakeLists.txt',
 r/'firmware/bluetooth/main/Kconfig.projbuild',r/'firmware/bluetooth/sdkconfig.defaults',
 r/'firmware/third_party/minimp3/minimp3.h',r/'config/bluetooth-pinmap.json',
 r/'scripts/build_bluetooth_probe.sh',r/'scripts/check_idf_esp32_dependencies.py',
 r/'scripts/generate_sample_rate_coeffs.py',Path(__file__)]
gcc=r/'tools/esp-idf-tools/tools/xtensa-esp-elf/esp-14.2.0_20250730/xtensa-esp-elf/bin/xtensa-esp32-elf-size'
size=subprocess.check_output([str(gcc),'-A',str(b/'hyottoko_bt_probe.elf')],text=True)
report={'status':'build_PASS','target':'esp32 / ESP32-MINI-1-N4','hardware_tested':False,
 'idf_commit':subprocess.check_output(['git','-C',str(r/'tools/esp-idf'),'rev-parse','HEAD'],text=True).strip(),
 'sdkconfig_sha256':digest(out/'sdkconfig.txt'),
 'source_sha256':{str(p.relative_to(r)):digest(p) for p in sorted(paths)},
 'artifacts':artifacts,'flash_files':flash['flash_files'],
 'elf_sections':size,
 'features':['PLAY hold: discovery + SDP Audio Sink qualification',
 'Explicit confirmation for unique sink; up to eight SDP-qualified sinks selectable with PREV/NEXT',
 'Multiple-sink tone-only audition: generation-fenced callback completion, second PLAY before peer STORE/music; cancellation and 30s timeout disconnect first',
 'Overflow/incomplete search refused; unknown or unselected peers disconnected',
 'NVS selected peer after connection; bounded reconnect and timeout fences',
 'Switched ADC1 GPIO39 battery estimate: factory calibration only, 80ms settle, 32 calibrated samples, unknown on errors; provisional low-voltage LED warning',
 'PLAY debounce and state LED','Software pause/resume and nine volume levels with gain ramp',
 'Versioned NVS volume/pause record; deferred writes',
 'Recursive sorted read-only SD MP3 snapshot: 128 tracks, 255-byte paths, depth 8',
 'PREV/NEXT bounded commands and automatic repeat-all; consumer-acknowledged track discard',
 '9 MP3 source rates 8..48kHz -> 44100Hz stereo: 96-tap streaming FIR with const phase tables; 44100 bit-exact bypass',
 'Card detect external GPIO34; hot removal/read-open I/O errors close/unmount/remount and rescan without formatting',
 'Media-generation commands reject stale old-card selection; uncertain cleanup latches source fault',
 'Live media remount reuses latest RAM checkpoint with sampled file identity validation; changed file restarts, missing path selects first track',
 'Versioned CRC earlier-frame checkpoint: sampled file identity, consumed-PCM anchors, cold track/offset restore and bounded NVS store/retry',
 'Explicit decodable PREV/NEXT selection checkpoints offset zero while paused/offline before PCM publication; cold restore and same-file restart policy'],
 'limits':['No execution on ESP32 or headphones',
 'Headless sink identification requires hearing a trial tone and explicit second PLAY; callback completion is not proof of hearing or headphone compatibility',
 'Trial can establish a Bluetooth bond before app peer confirmation; rejecting a trial preserves the app peer but does not automatically erase stack bonds',
 'Mono/stereo source rates 8000/11025/12000/16000/22050/24000/32000/44100/48000; format changes inside one track refused',
 'Directory snapshot fixed until remount; no gapless playback',
 'Versioned CRC checkpoint saves exact path, sampled file identity and earlier MP3 frame offset; periodic NVS writes and cold resume implemented, no hardware execution',
 'Checkpoint uses consumed PCM with two-second replay margin, not exact heard position; headphone/BT latency and uninterrupted reconnect continuity unverified',
 'Sampled head/tail identity cannot detect every middle-only file edit; resume identity limited to nonempty files at most INT32_MAX bytes',
 'Corrupt/missing tracks require explicit PREV/NEXT; uncertain cleanup/initial GPIO failure requires reset',
 'Hot removal/I/O recovery tested only through host shims; no IDF/SD electrical fault emulation or physical proof',
 'Resampler synthetic-tone/host checks do not establish Xtensa realtime or all MP3 compatibility; filter overshoot clips near full scale',
 'No measured CPU/heap/stack/runtime/RF or power'],
 'design_ready':False}
(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
(r/'firmware/reports/bluetooth-build.json').write_text(json.dumps(report,indent=2)+'\n')
print('Bluetooth probe build collected:',artifacts['hyottoko_bt_probe.bin']['bytes'],'bytes; no hardware proof')
print(size)
