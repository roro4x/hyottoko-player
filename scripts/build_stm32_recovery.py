"""Link STM32 buttons/playlist/pause/volume control over file playback."""
from pathlib import Path
import subprocess,json,hashlib,shlex
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'firmware/stm32-wired/recovery'
PLAY=SRC.with_name('playback');FAT=SRC.with_name('fatfs');SD=SRC.with_name('sd');VENDOR=FAT/'vendor';PCM=SRC;CODEC=SRC.with_name('codec');BOOT=SRC.with_name('boot');OUT=ROOT/'firmware/artifacts/stm32-wired-recovery'
ARM=ROOT/'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin';OUT.mkdir(exist_ok=True)
commands=[]
def run(args):
    commands.append(shlex.join(map(str,args)))
    r=subprocess.run(list(map(str,args)),capture_output=True,text=True,cwd=ROOT)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr
contract=json.loads((ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json').read_text())
pins={r['port']:r for r in contract['assignments']}
for port,pin,net in [('PA8','41','MCU_I2S_BCLK'),('PA9','42','MCU_I2S_LRCLK'),('PA10','43','MCU_I2S_DOUT')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net and pins[port]['alternate_function']=='AF13'
for port,pin,net in [('PB6','58','I2C_SCL'),('PB7','59','I2C_SDA')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net and pins[port]['alternate_function']=='AF4'
for port,pin,net in [('PA5','21','SD_SCK_MCU'),('PA6','22','SD_MISO'),('PA7','23','SD_MOSI_MCU')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net and pins[port]['alternate_function']=='AF5',pins[port]
for port,pin,net in [('PA4','20','SD_CS_N'),('PC4','24','SD_DETECT_N')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net
RATE=ROOT/'firmware/bluetooth/main';MP3=ROOT/'firmware/third_party/minimp3'
host_output='Parent playback host suites retained; new control suites reported separately'

host_flags=['-std=c11','-O2','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I'+str(SRC),'-I'+str(PLAY),'-I'+str(RATE),'-I'+str(MP3),'-I'+str(VENDOR),'-I'+str(SD),'-I'+str(ROOT/'firmware/src')]
ui_host=OUT/'ui-host'
run(['clang','-I'+str(ROOT/'firmware/tests/stm32_ui_stubs'),*host_flags,SRC/'ui.c',RATE/'button.c',ROOT/'firmware/tests/test_stm32_ui.c','-o',ui_host])
(OUT/'ui-host-check.txt').write_text(run([ui_host]))
list_host=OUT/'playlist-host'
run(['clang',*host_flags,'-I'+str(ROOT/'firmware/artifacts/stm32-fatfs-images'),VENDOR/'ff.c',VENDOR/'ffunicode.c',FAT/'diskio_sd.c',SRC/'playlist_fs.c',ROOT/'firmware/tests/test_stm32_playlist.c','-o',list_host])
list_output=''
for name in ['fat16-sfd','fat32-sfd','fat32-mbr']:
    list_output+=name+': '+run([list_host,ROOT/f'firmware/artifacts/stm32-fatfs-images/{name}.img'])
(OUT/'playlist-host-check.txt').write_text(list_output)
limits_host=OUT/'playlist-limits-host'
run(['clang',*host_flags,SRC/'playlist_fs.c',ROOT/'firmware/tests/test_stm32_playlist_limits.c','-o',limits_host])
(OUT/'playlist-limits-host-check.txt').write_text(run([limits_host]))

flags=['-std=c11','-O2','-g3','-Wall','-Wextra','-Werror','-mcpu=cortex-m4','-mthumb',
 '-mfloat-abi=hard','-mfpu=fpv4-sp-d16','-ffreestanding','-fno-builtin',
 '-ffunction-sections','-fdata-sections','-fstack-usage','-fno-unwind-tables','-fno-asynchronous-unwind-tables',
 '-DSTM32L496xx','-I'+str(SRC),'-I'+str(PLAY),'-I'+str(RATE),'-I'+str(MP3),'-I'+str(VENDOR),'-I'+str(SD),'-I'+str(PCM),'-I'+str(CODEC),'-I'+str(BOOT),'-I'+str(ROOT/'firmware/src'),'-I'+str(BOOT/'vendor/st'),'-I'+str(BOOT/'vendor/cmsis')]
objects=[];sources=[BOOT/'boot_sequence.c',SRC/'target.c',SD/'codec_target.c',SD/'sd_target.c',FAT/'diskio_sd.c',PLAY/'audio_file.c',PLAY/'decoder.c',PLAY/'sample_rate.c',PLAY/'runtime.c',SRC/'playlist_fs.c',SRC/'ui.c',RATE/'button.c',VENDOR/'ff.c',VENDOR/'ffunicode.c',CODEC/'i2c_bus.c',PCM/'stream.c',PCM/'pcm_stream.c',PLAY/'pcm_queue.c',PCM/'producer.c',ROOT/'firmware/src/sd_spi.c',ROOT/'firmware/src/aic3206.c',BOOT/'vendor/st/startup_stm32l496xx.s']
for source in sources:
    obj=OUT/(source.stem+'.o');objects.append(obj)
    run([ARM/'arm-none-eabi-gcc',*flags,'-c',source,'-o',obj])
elf=OUT/'hyottoko-stm32-recovery.elf';binary=elf.with_suffix('.bin')
run([ARM/'arm-none-eabi-gcc','-mcpu=cortex-m4','-mthumb','-mfloat-abi=hard','-mfpu=fpv4-sp-d16',
 '-nostdlib','-T'+str(SRC/'stm32l496re.ld'),'-Wl,--gc-sections,--fatal-warnings','-Wl,--undefined=aic3206_stop','-Wl,--undefined=hy_pcm_request_silence',
 '-Wl,-Map='+str(elf.with_suffix('.map')),*objects,'-lgcc','-o',elf])
for fmt,suffix in [('binary','.bin'),('ihex','.hex')]:run([ARM/'arm-none-eabi-objcopy','-O',fmt,elf,elf.with_suffix(suffix)])
undefined=run([ARM/'arm-none-eabi-nm','-u',elf]);assert not undefined.strip()
(OUT/'sections.txt').write_text(run([ARM/'arm-none-eabi-size','-A',elf]))
(OUT/'disassembly.txt').write_text(run([ARM/'arm-none-eabi-objdump','-d',elf]))
(OUT/'elf-headers.txt').write_text(run([ARM/'arm-none-eabi-readelf','-h','-l','-S',elf]))
paths=[ROOT/'firmware/tests/test_stm32_playlist_limits.c',Path(__file__),*SRC.glob('*.c'),*SRC.glob('*.h'),ROOT/'firmware/tests/test_stm32_ui.c',ROOT/'firmware/tests/test_stm32_playlist.c',ROOT/'firmware/tests/stm32_ui_stubs/stm32l496xx.h',*PLAY.glob('*.c'),*PLAY.glob('*.h'),RATE/'button.c',RATE/'button.h',ROOT/'firmware/tests/test_stm32_fir_cache.c',ROOT/'firmware/tests/test_stm32_pcm_queue.c',ROOT/'firmware/tests/sample_rate_test.c',ROOT/'firmware/tests/stm32_reference_rate.c',ROOT/'scripts/generate_stm32_fir_cache.py',SRC/'stm32l496re.ld',MP3/'minimp3.h',RATE/'sample_rate.c',RATE/'sample_rate.h',RATE/'sample_rate_coeffs.h',FAT/'diskio_sd.c',*VENDOR.glob('*.c'),*VENDOR.glob('*.h'),SD/'sd_target.c',SD/'sd_target.h',SD/'codec_target.c',SD/'codec_target.h',*PCM.glob('*.c'),PCM/'stream.h',PLAY/'pcm_queue.h',ROOT/'firmware/src/sd_spi.c',ROOT/'firmware/src/sd_spi.h',CODEC/'codec_target.c',CODEC/'codec_target.h',CODEC/'i2c_bus.c',CODEC/'i2c_bus.h',SRC.with_name('stream')/'stream.h',ROOT/'firmware/src/aic3206.c',ROOT/'firmware/src/aic3206.h',ROOT/'firmware/tests/test_stm32_audio_file.c',BOOT/'boot_sequence.c',BOOT/'boot_sequence.h',BOOT/'stm32l496re.ld',
 BOOT/'vendor/st/startup_stm32l496xx.s',BOOT/'vendor/st/stm32l496xx.h',SRC.parent/'clock_contract.h',
 ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json']
report=dict(status='LINKED_STM32_RECOVERY_IMAGE_BUILD_PASS',full_player=False,hardware_executed=False,
 image_bytes=binary.stat().st_size,image_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
 DMA=dict(controller=2,channel=1,request=1,word_bits=16,words=1024,stereo_frames=512,circular=True),
 codec_reset_released_on_success=True,undefined_symbols=0,host_result='UI, real FatFs playlist and synthetic playlist limits PASS under ASan/UBSan',
 I2C=dict(kernel="PCLK1",kernel_hz=79027200,timingr=0xf0943131,analog_filter=True,digital_filter=0,address_7bit=0x18,transaction_timeout_ms=10,poll_limit=100000),
 limits=['Buttons, recursive playlist, pause/resume/volume/track controls; persistent resume not integrated; runtime media remount added',
         'Build is separate from execution/MMIO model report; no silicon timing or signal integrity proof'],
 sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()})
(OUT/'build-report.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'commands.txt').write_text('\n'.join(commands)+'\n')
print(json.dumps({k:report[k] for k in ['status','image_bytes','DMA']},indent=2))
