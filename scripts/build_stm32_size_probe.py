"""Compile reusable audio code for M4F and inventory an explicit memory scenario.
Does not build STM32 firmware, qualify RAM bank placement, or measure timing.
"""
from pathlib import Path
import hashlib
import json
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'firmware/artifacts/stm32-size-probe'
OUT.mkdir(parents=True, exist_ok=True)
TOOL = ROOT / 'tools/xpack-arm-none-eabi-gcc-15.2.1-1.1/bin'
MAIN = ROOT / 'firmware/bluetooth/main'
flags = ['-std=c11', '-O3', '-g', '-Wall', '-Wextra', '-Werror',
         '-mcpu=cortex-m4', '-mthumb', '-mfloat-abi=hard', '-mfpu=fpv4-sp-d16',
         '-ffunction-sections', '-fdata-sections', '-fstack-usage',
         '-I' + str(MAIN), '-I' + str(ROOT / 'firmware/third_party/minimp3')]
decoder = OUT / 'decoder.c'
decoder.write_text('#define MINIMP3_ONLY_MP3\n#define MINIMP3_NO_SIMD\n'
                   '#define MINIMP3_IMPLEMENTATION\n#include "minimp3.h"\n')
sources = [ROOT / 'firmware/experiments/stm32-size-probe.c', decoder, MAIN / 'sample_rate.c']
commands, objects = [], []
for source in sources:
    obj = OUT / (source.stem + '.o')
    args = [str(TOOL / 'arm-none-eabi-gcc'), *flags, '-c', str(source), '-o', str(obj)]
    subprocess.run(args, check=True, capture_output=True, text=True)
    commands.append(shlex.join(args)); objects.append(obj)
(OUT / 'commands.txt').write_text('\n'.join(commands) + '\n')
sections = subprocess.check_output([str(TOOL / 'arm-none-eabi-size'), '-A', *map(str, objects)], text=True)
(OUT / 'sections.txt').write_text(sections)
symbols = subprocess.check_output([str(TOOL / 'arm-none-eabi-nm'), '-S', '--size-sort', str(objects[0])], text=True)
(OUT / 'memory-symbols.txt').write_text(symbols)
allocations = []
for line in symbols.splitlines():
    fields = line.split()
    if len(fields) == 4 and fields[2] in ['B', 'b', 'D', 'd']:
        allocations.append({'name': fields[3], 'bytes': int(fields[1], 16),
                            'kind': 'assumed_reserve' if fields[3].startswith('reserve_') else 'existing_type_or_capacity'})
frames = []
for path in sorted(OUT.glob('*.su')):
    for line in path.read_text().splitlines():
        location, size, kind = line.rsplit('\t', 2)
        frames.append({'function': location.replace(str(ROOT) + '/', ''), 'bytes': int(size), 'kind': kind})
total = sum(a['bytes'] for a in allocations)
bound_sources = [Path(__file__), ROOT / 'firmware/experiments/stm32-size-probe.c',
                 ROOT / 'firmware/third_party/minimp3/minimp3.h', MAIN / 'sample_rate.c',
                 *MAIN.glob('*.h')]
report = {
    'status': 'CORTEX_M4F_OBJECTS_COMPILED', 'application_built': False,
    'hardware_tested': False, 'realtime_proven': False, 'ram_bank_placement_proven': False,
    'target_assumption': 'Cortex-M4F objects; STM32L452RE/L496RE aggregate memory comparison only, no production linker script',
    'compiler': subprocess.check_output([str(TOOL / 'arm-none-eabi-gcc'), '--version'], text=True).splitlines()[0],
    'flags': flags, 'scenario_reserved_ram_bytes': total,
    'total_sram_bytes': 160*1024, 'unreserved_sram_bytes': 160*1024-total,
    'candidate_sram_budgets': {
        'STM32L452RE': {'total_bytes': 160*1024, 'unreserved_bytes': 160*1024-total},
        'STM32L496RE': {'total_bytes': 320*1024, 'unreserved_bytes': 320*1024-total},
    },
    'allocations': sorted(allocations, key=lambda a: -a['bytes']),
    'largest_compiler_frames': sorted(frames, key=lambda f: -f['bytes'])[:12],
    'limits': ['Objects are not a linked firmware image; section sizes include unreferenced functions',
               'HAL/FatFs/RTOS/BM83 driver and heap metadata reserves are assumptions, not a verified port',
               'Per-function stack frames are not a whole-call-chain stack bound',
               'SRAM bank accessibility, DMA alignment/cache policy, audio clocks and real-time remain open',
               'A Cortex-M4 compile does not establish the system current or battery compatibility'],
    'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(bound_sources))},
}
(OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ['status', 'scenario_reserved_ram_bytes', 'unreserved_sram_bytes', 'largest_compiler_frames']}, indent=2))
