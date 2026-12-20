"""Link SAI/DMA zero-stream firmware against the frozen validated boot layer."""
from pathlib import Path
import subprocess,json,hashlib,shlex
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'firmware/stm32-wired/stream'
BOOT=SRC.with_name('boot');OUT=ROOT/'firmware/artifacts/stm32-wired-stream'
ARM=ROOT/'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin';OUT.mkdir(exist_ok=True)
commands=[]
def run(args):
    commands.append(shlex.join(map(str,args)))
    r=subprocess.run(list(map(str,args)),capture_output=True,text=True)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr
contract=json.loads((ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json').read_text())
pins={r['port']:r for r in contract['assignments']}
for port,pin,net in [('PA8','41','MCU_I2S_BCLK'),('PA9','42','MCU_I2S_LRCLK'),('PA10','43','MCU_I2S_DOUT')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net and pins[port]['alternate_function']=='AF13'
flags=['-std=c11','-O2','-g3','-Wall','-Wextra','-Werror','-mcpu=cortex-m4','-mthumb',
 '-mfloat-abi=hard','-mfpu=fpv4-sp-d16','-ffreestanding','-fno-builtin',
 '-ffunction-sections','-fdata-sections','-fstack-usage','-fno-unwind-tables','-fno-asynchronous-unwind-tables',
 '-DSTM32L496xx','-I'+str(SRC),'-I'+str(BOOT),'-I'+str(BOOT/'vendor/st'),'-I'+str(BOOT/'vendor/cmsis')]
objects=[];sources=[BOOT/'boot_sequence.c',SRC/'target.c',SRC/'stream.c',BOOT/'vendor/st/startup_stm32l496xx.s']
for source in sources:
    obj=OUT/(source.stem+'.o');objects.append(obj)
    run([ARM/'arm-none-eabi-gcc',*flags,'-c',source,'-o',obj])
elf=OUT/'hyottoko-stm32-stream.elf';binary=elf.with_suffix('.bin')
run([ARM/'arm-none-eabi-gcc','-mcpu=cortex-m4','-mthumb','-mfloat-abi=hard','-mfpu=fpv4-sp-d16',
 '-nostdlib','-T'+str(BOOT/'stm32l496re.ld'),'-Wl,--gc-sections,--fatal-warnings',
 '-Wl,-Map='+str(elf.with_suffix('.map')),*objects,'-lgcc','-o',elf])
for fmt,suffix in [('binary','.bin'),('ihex','.hex')]:run([ARM/'arm-none-eabi-objcopy','-O',fmt,elf,elf.with_suffix(suffix)])
undefined=run([ARM/'arm-none-eabi-nm','-u',elf]);assert not undefined.strip()
(OUT/'sections.txt').write_text(run([ARM/'arm-none-eabi-size','-A',elf]))
(OUT/'disassembly.txt').write_text(run([ARM/'arm-none-eabi-objdump','-d',elf]))
(OUT/'elf-headers.txt').write_text(run([ARM/'arm-none-eabi-readelf','-h','-l','-S',elf]))
paths=[Path(__file__),*SRC.rglob('*'),BOOT/'boot_sequence.c',BOOT/'boot_sequence.h',BOOT/'stm32l496re.ld',
 BOOT/'vendor/st/startup_stm32l496xx.s',BOOT/'vendor/st/stm32l496xx.h',SRC.parent/'clock_contract.h',
 ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json']
report=dict(status='LINKED_STM32_SAI_DMA_ZERO_IMAGE_BUILD_PASS',full_player=False,hardware_executed=False,
 image_bytes=binary.stat().st_size,image_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
 DMA=dict(controller=2,channel=1,request=1,word_bits=16,words=1024,stereo_frames=512,circular=True),
 codec_reset_released=False,undefined_symbols=0,
 limits=['Zero source only; no producer ownership/refill or MP3/I2C/SPI/FatFs application',
         'Build is separate from execution/MMIO model report; no silicon timing or signal integrity proof'],
 sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()})
(OUT/'build-report.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'commands.txt').write_text('\n'.join(commands)+'\n')
print(json.dumps({k:report[k] for k in ['status','image_bytes','DMA']},indent=2))
