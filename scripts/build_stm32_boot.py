"""Build a linked boot/clock diagnostic, not the full MP3 application."""
from pathlib import Path
import subprocess,json,hashlib,shlex
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'firmware/stm32-wired/boot';OUT=ROOT/'firmware/artifacts/stm32-wired-boot'
ARM=ROOT/'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin';OUT.mkdir(exist_ok=True)
commands=[]
pinmap=json.loads((ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json').read_text())
pins={p['port']:p for p in pinmap['assignments']}
for port,pin,net in [('PB0','26','AUDIO_RESET_N'),('PB12','33','TEMPERATURE_OK'),
                     ('PB13','34','CHARGE_INHIBIT'),('PA4','20','SD_CS_N'),
                     ('PC11','52','STATUS_LED_CONTROL')]:
    assert pins[port]['pin']==pin and pins[port]['net']==net,(port,pins[port])
def run(args):
    commands.append(shlex.join(map(str,args)))
    r=subprocess.run(list(map(str,args)),capture_output=True,text=True)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr

host=OUT/'boot-host'
host_result=run(['clang','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-omit-frame-pointer','-I'+str(SRC),ROOT/'firmware/tests/test_stm32_boot.c',SRC/'boot_sequence.c','-o',host])
host_result+=run([host]);(OUT/'host-check.txt').write_text(host_result)
flags=['-std=c11','-O2','-g3','-Wall','-Wextra','-Werror','-mcpu=cortex-m4','-mthumb',
       '-mfloat-abi=hard','-mfpu=fpv4-sp-d16','-ffreestanding','-fno-builtin',
       '-ffunction-sections','-fdata-sections','-fstack-usage','-fno-unwind-tables',
       '-fno-asynchronous-unwind-tables','-DSTM32L496xx',
       '-I'+str(SRC),'-I'+str(SRC/'vendor/st'),'-I'+str(SRC/'vendor/cmsis')]
objects=[]
for source in [SRC/'boot_sequence.c',SRC/'target.c',SRC/'vendor/st/startup_stm32l496xx.s']:
    target=OUT/(source.stem+'.o');objects.append(target)
    run([ARM/'arm-none-eabi-gcc',*flags,'-c',source,'-o',target])
elf=OUT/'hyottoko-stm32-boot.elf';binary=elf.with_suffix('.bin');hexfile=elf.with_suffix('.hex')
run([ARM/'arm-none-eabi-gcc','-mcpu=cortex-m4','-mthumb','-mfloat-abi=hard','-mfpu=fpv4-sp-d16',
     '-nostdlib','-T'+str(SRC/'stm32l496re.ld'),'-Wl,--gc-sections,--fatal-warnings',
     '-Wl,-Map='+str(elf.with_suffix('.map')),*objects,'-lgcc','-o',elf])
run([ARM/'arm-none-eabi-objcopy','-O','binary',elf,binary]);run([ARM/'arm-none-eabi-objcopy','-O','ihex',elf,hexfile])
sections=run([ARM/'arm-none-eabi-size','-A',elf]);(OUT/'sections.txt').write_text(sections)
undefined=run([ARM/'arm-none-eabi-nm','-u',elf]);assert not undefined.strip(),undefined
(OUT/'disassembly.txt').write_text(run([ARM/'arm-none-eabi-objdump','-d',elf]))
(OUT/'elf-headers.txt').write_text(run([ARM/'arm-none-eabi-readelf','-h','-l','-S',elf]))
data=binary.read_bytes();sp=int.from_bytes(data[:4],'little');reset=int.from_bytes(data[4:8],'little')
assert sp==0x20040000 and reset&1 and 0x08000000<reset<0x08080000
paths=[Path(__file__),ROOT/'firmware/tests/test_stm32_boot.c',
       ROOT/'hardware/stm32-jack25/system-guard/connected-pinmap.json',
       ROOT/'firmware/stm32-wired/clock_contract.h',*SRC.rglob('*')]
report=dict(status='LINKED_STM32_BOOT_DIAGNOSTIC_BUILD_PASS',full_player=False,hardware_executed=False,
            cpu_emulation_performed_by_build_script=False,host_sanitizer_result=host_result.strip(),
            compiler=run([ARM/'arm-none-eabi-gcc','--version']).splitlines()[0],
            image=str(binary.relative_to(ROOT)),image_bytes=len(data),initial_SP=hex(sp),reset_vector=hex(reset),
            image_sha256=hashlib.sha256(data).hexdigest(),undefined_symbols=0,
            memory=dict(flash_bytes=512*1024,SRAM1_bytes=256*1024,SRAM2_declared_but_unused_bytes=64*1024,stack_reserved_bytes=8192),
            limits=['Boot/clock/GPIO diagnostic only: audio kept reset, no SAI/DMA, I2C, SPI, MP3 or filesystem',
                    'Poll iteration bounds are not calibrated time durations',
                    'No peripheral/electrical behavior or real-time audio inferred from compilation',
                    'SRAM2 is unused; full application bank placement remains future work'],
            sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()})
(OUT/'build-report.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'commands.txt').write_text('\n'.join(commands)+'\n')
print(json.dumps({k:report[k] for k in ['status','image_bytes','initial_SP','reset_vector','host_sanitizer_result']},indent=2))
