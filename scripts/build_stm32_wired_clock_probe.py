"""Host codec-plan check and genuine M4F object compile; no firmware image."""
from pathlib import Path
import hashlib,json,subprocess,shlex
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/artifacts/stm32-wired-clock';OUT.mkdir(exist_ok=True)
ARM=ROOT/'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin'
test=ROOT/'firmware/tests/test_stm32_wired_clock.c';codec=ROOT/'firmware/src/aic3206.c'
include=['-I'+str(ROOT/'firmware/src'),'-I'+str(ROOT/'firmware/stm32-wired')]
commands=[]
def run(args):
    commands.append(shlex.join(args))
    r=subprocess.run(args,capture_output=True,text=True,check=True)
    return r.stdout+r.stderr
binary=OUT/'codec-clock-host'
run(['clang','-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-omit-frame-pointer',
     *include,str(test),str(codec),'-o',str(binary)])
host_output=run([str(binary)])
assert 'actual codec driver plan: PASS' in host_output
flags=['-std=c11','-O3','-Wall','-Wextra','-Werror','-mcpu=cortex-m4','-mthumb',
       '-mfloat-abi=hard','-mfpu=fpv4-sp-d16','-ffunction-sections','-fdata-sections','-fstack-usage']
objects=[]
for source in [test,codec]:
    target=OUT/(source.stem+'-m4f.o');objects.append(target)
    run([str(ARM/'arm-none-eabi-gcc'),*flags,*include,'-c',str(source),'-o',str(target)])
headers=run([str(ARM/'arm-none-eabi-objdump'),'-f',*map(str,objects)])
assert headers.count('elf32-littlearm')==2
(OUT/'object-headers.txt').write_text(headers)
sections=run([str(ARM/'arm-none-eabi-size'),'-A',*map(str,objects)])
(OUT/'object-sections.txt').write_text(sections)
frames=[]
for path in sorted(OUT.glob('*-m4f.su')):
    for line in path.read_text().splitlines():
        function,size,kind=line.rsplit('\t',2)
        frames.append(dict(function=function.replace(str(ROOT)+'/', ''),bytes=int(size),kind=kind))
(OUT/'commands.txt').write_text('\n'.join(commands)+'\n')
(OUT/'host-codec-check.txt').write_text(host_output)
paths=[Path(__file__),test,codec,ROOT/'firmware/src/aic3206.h',ROOT/'firmware/stm32-wired/clock_contract.h']
report=dict(status='HOST_CODEC_CLOCK_CHECK_AND_M4F_OBJECT_COMPILE_PASS',
    host_sanitizers=['AddressSanitizer','UndefinedBehaviorSanitizer'],host_stdout=host_output,
    compiler=subprocess.check_output([str(ARM/'arm-none-eabi-gcc'),'--version'],text=True).splitlines()[0],
    flags=flags,objects=[str(p.relative_to(ROOT)) for p in objects],
    largest_compiler_frames=sorted(frames,key=lambda f:-f['bytes'])[:8],
    application_linked=False,hardware_executed=False,clock_startup_implemented=False,
    limits=['Object compilation only; printf/assert callbacks in the probe are not linked as target firmware',
            'Per-function stack usage is not the bound for a complete call chain',
            'Host codec-plan check does not execute STM32 peripherals or measure sound'],
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
(OUT/'codec-probe-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(status=report['status'],application_linked=False,largest_frames=report['largest_compiler_frames'][:3]),indent=2))
