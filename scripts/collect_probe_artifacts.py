"""Collect the explicitly incomplete decoder probe, preserving provenance."""
from pathlib import Path
import subprocess,json,hashlib,re
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'firmware/bringup/build'
OUT=ROOT/'firmware/artifacts/decoder-probe';OUT.mkdir(parents=True,exist_ok=True)
tool=ROOT/'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin'
def run(args):return subprocess.check_output([str(a) for a in args],text=True,cwd=ROOT)
files=[]
for ext in ['elf','bin','hex','uf2']:
    p=BUILD/('decoder_probe.'+ext);data=p.read_bytes();(OUT/p.name).write_bytes(data)
    files.append(dict(file=p.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
assembly=run([tool/'arm-none-eabi-objdump','-d',BUILD/'decoder_probe.elf'])
report=dict(status='cross_compile_pass',target='RP2354A A4, ARM Cortex-M33',sdk='2.2.0',
    sdk_commit=run(['git','-C',ROOT/'tools/pico-sdk','rev-parse','HEAD']).strip(),
    compiler=run([tool/'arm-none-eabi-gcc','--version']).splitlines()[0],
    compiler_archive_sha256='574082d35e49a2bcbdc355836b2a3ae5e5bb3b9456c9f5e37177db2ab4aad870',
    minimp3_commit='ea99364f61c14656440e8d77e9c233ccf3124633',
    minimp3_header_sha256=hashlib.sha256((ROOT/'firmware/third_party/minimp3/minimp3.h').read_bytes()).hexdigest(),
    picotool_commit=run(['git','-C',BUILD/'_deps/picotool-src','rev-parse','HEAD']).strip(),
    uf2_info=run([BUILD/'_deps/picotool/picotool','info','-a',BUILD/'decoder_probe.uf2']),
    elf_size_output=run([tool/'arm-none-eabi-size',BUILD/'decoder_probe.elf']),
    source_stack_usage=(BUILD/'CMakeFiles/decoder_probe.dir/decoder_probe.c.su').read_text(),
    fpu_arithmetic_instructions_found=len(re.findall(r'\bv(?:mul|add|sub|fma|div)\.f32\b',assembly)),
    files=files,hardware_executed=False,player_firmware_complete=False)
encoded=json.dumps(report,indent=2)+'\n'
(OUT/'manifest.json').write_text(encoded)
(ROOT/'firmware/reports/arm-build.json').write_text(encoded)
print('Collected decoder probe ELF/BIN/HEX/UF2; not a complete player image')

# A separate image exercises codec control and zero-only I2S on a future board.
# Keep its scope distinct from the MP3 decoding image above.
codec_out=ROOT/'firmware/artifacts/codec-probe';codec_out.mkdir(parents=True,exist_ok=True)
codec_files=[]
for ext in ['elf','bin','hex','uf2']:
    p=BUILD/('codec_probe.'+ext);data=p.read_bytes();(codec_out/p.name).write_bytes(data)
    codec_files.append(dict(file=p.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
symbols=run([tool/'arm-none-eabi-nm','-n',BUILD/'codec_probe.elf'])
zero_match=re.search(r'^([0-9a-f]+)\s+\w\s+zero_word$',symbols,re.M)
assert zero_match,'DMA zero source symbol missing'
zero_address=int(zero_match[1],16)
assert 0x20000000<=zero_address<0x20082000,'DMA silence must reside in SRAM, not XIP'
source_files=[ROOT/'firmware/bringup/codec_probe.c',ROOT/'firmware/bringup/CMakeLists.txt',
              ROOT/'firmware/bringup/hyottoko_rp2354.h',ROOT/'firmware/bringup/hyottoko_pinmap.h',
              ROOT/'config/wired-pinmap.json']+sorted((ROOT/'firmware/src').glob('*'))
stack={str(p.relative_to(BUILD)):p.read_text() for filename in ['aic3206.c.su','aic3206_pico.c.su','i2s_clock.c.su','codec_probe.c.su'] for p in BUILD.rglob(filename)}
codec_report=dict(status='cross_compile_pass',scope='Muted codec sequence and endless-zero I2S/DMA qualification; no MP3/SD playback',
 target='RP2354A A4, Cortex-M33',sdk=report['sdk'],sdk_commit=report['sdk_commit'],compiler=report['compiler'],
 uf2_info=run([BUILD/'_deps/picotool/picotool','info','-a',BUILD/'codec_probe.uf2']),
 elf_size_output=run([tool/'arm-none-eabi-size',BUILD/'codec_probe.elf']),
 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
 stack_usage=stack,zero_dma_source_address=hex(zero_address),files=codec_files,
 sys_clock_hz=120000000,bclk_per_frame=128,provisional_gpio={'I2C0_SDA':0,'I2C0_SCL':1,'I2S_DATA':2,'I2S_BCLK':3,'I2S_WCLK':4,'CODEC_RESET_N':5,'UART0_TX':16,'UART0_RX':17},
 pio_upstream=json.loads((ROOT/'firmware/third_party/pico-extras/provenance.json').read_text()),
 hardware_executed=False,player_firmware_complete=False)
encoded=json.dumps(codec_report,indent=2)+'\n'
(codec_out/'manifest.json').write_text(encoded)
(codec_out/'LICENSE-pico-extras').write_bytes((ROOT/'firmware/third_party/pico-extras/LICENSE').read_bytes())
(ROOT/'firmware/reports/codec-arm-build.json').write_text(encoded)
print('Collected separate MUTED codec probe; DMA zero source verified in SRAM')

# Integrated flash decoder -> packed SPSC queue -> ping-pong DMA/PIO image.
# Codec intentionally remains digitally muted; this is not an SD player.
stream_out=ROOT/'firmware/artifacts/stream-probe';stream_out.mkdir(parents=True,exist_ok=True)
stream_files=[]
for ext in ['elf','bin','hex','uf2']:
    p=BUILD/('stream_probe.'+ext);data=p.read_bytes();(stream_out/p.name).write_bytes(data)
    stream_files.append(dict(file=p.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
nm=run([tool/'arm-none-eabi-nm','-S','-n',BUILD/'stream_probe.elf'])
storage={}
for label in ['stream','queue','worker_stack','pcm','staging']:
    match=re.search(r'^([0-9a-f]+)\s+([0-9a-f]+)\s+\w\s+'+label+r'$',nm,re.M)
    assert match,label
    address,size=(int(x,16) for x in match.groups())
    assert 0x20000000<=address<address+size<=0x20082000,(label,address,size)
    if label=='stream':assert address%8192==0,'DMA ring owner alignment'
    storage[label]={'address':hex(address),'bytes':size}
assert storage['worker_stack']['bytes']==32768
files=[ROOT/'firmware/bringup/stream_probe.c',ROOT/'firmware/bringup/CMakeLists.txt',
       ROOT/'firmware/bringup/hyottoko_rp2354.h',ROOT/'firmware/bringup/hyottoko_pinmap.h',
       ROOT/'config/wired-pinmap.json',ROOT/'firmware/fixtures/vectors.h',ROOT/'firmware/third_party/minimp3/minimp3.h']+sorted((ROOT/'firmware/src').glob('*'))
stack={str(p.relative_to(BUILD)):p.read_text() for filename in ['stream_probe.c.su','i2s_pcm.c.su','pcm_queue.c.su'] for p in BUILD.rglob(filename)}
stream_report=dict(status='cross_compile_pass',scope='Flash44100 stereo MP3 -> core1 decode -> SPSC PCM -> ping-pong DMA/PIO -> MUTED codec; NO SD',
 target='RP2354A A4, Cortex-M33',sdk=report['sdk'],sdk_commit=report['sdk_commit'],compiler=report['compiler'],
 files=stream_files,source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
 uf2_info=run([BUILD/'_deps/picotool/picotool','info','-a',BUILD/'stream_probe.uf2']),
 elf_size_output=run([tool/'arm-none-eabi-size',BUILD/'stream_probe.elf']),stack_usage=stack,sram_symbols=storage,
 irq_deadline_at_48000_ms=512*1000/48000,queue_blocks=4,frames_per_block=512,
 hardware_executed=False,player_firmware_complete=False,
 limitations=['DMA IRQ deadline/clock waveform not measured','Late IRQ can replay stale samples before fault detection; ring limits read addresses','No SD/FAT filesystem, UI, file selection or normal unmute/playback'])
encoded=json.dumps(stream_report,indent=2)+'\n'
(stream_out/'manifest.json').write_text(encoded)
(stream_out/'LICENSE-minimp3').write_bytes(ROOT.joinpath('firmware/third_party/minimp3/LICENSE').read_bytes())
(stream_out/'LICENSE-pico-extras').write_bytes(ROOT.joinpath('firmware/third_party/pico-extras/LICENSE').read_bytes())
ROOT.joinpath('firmware/reports/stream-arm-build.json').write_text(encoded)
print('Collected integrated flash stream probe; DMA storage/worker stack verified in SRAM; no hardware execution claimed')

sd_out=ROOT/'firmware/artifacts/sd-probe';sd_out.mkdir(parents=True,exist_ok=True)
sd_files=[]
for ext in ['elf','bin','hex','uf2']:
    p=BUILD/('sd_probe.'+ext);data=p.read_bytes();(sd_out/p.name).write_bytes(data)
    sd_files.append(dict(file=p.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
source_names=['firmware/bringup/sd_probe.c','firmware/bringup/CMakeLists.txt',
 'firmware/bringup/hyottoko_rp2354.h','firmware/bringup/hyottoko_pinmap.h','config/wired-pinmap.json',
 'firmware/src/sd_spi.c','firmware/src/sd_spi.h','firmware/src/sd_spi_pico.c','firmware/src/sd_spi_pico.h']
stack={str(p.relative_to(BUILD)):p.read_text() for name in ['sd_probe.c.su','sd_spi.c.su','sd_spi_pico.c.su'] for p in BUILD.rglob(name)}
sd_report=dict(status='cross_compile_pass',scope='READ-ONLY SD SPI initialization/CSD/sector0 diagnostic; NO FAT filesystem or audio',
 target='RP2354A A4, Cortex-M33',sdk=report['sdk'],sdk_commit=report['sdk_commit'],compiler=report['compiler'],
 source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in source_names},
 uf2_info=run([BUILD/'_deps/picotool/picotool','info','-a',BUILD/'sd_probe.uf2']),
 elf_size_output=run([tool/'arm-none-eabi-size',BUILD/'sd_probe.elf']),stack_usage=stack,files=sd_files,
 hardware_executed=False,player_firmware_complete=False,
 limitations=['Physical card/power/SPI waveform/CRC performance untested','No FAT/exFAT or file streaming','No write/format APIs; MMC and SDUC unsupported','IRQ stays enabled during hardware FIFO polling; deadlines not measured on device'])
encoded=json.dumps(sd_report,indent=2)+'\n'
(sd_out/'manifest.json').write_text(encoded)
ROOT.joinpath('firmware/reports/sd-arm-build.json').write_text(encoded)
print('Collected read-only SD SPI probe; no card or audio execution claimed')
