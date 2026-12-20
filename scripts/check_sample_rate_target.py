"""Inspect real Xtensa ELF resource placement, not host sizeof alone."""
from pathlib import Path
import subprocess,re,json,hashlib
ROOT=Path(__file__).resolve().parents[1];build=ROOT/'firmware/bluetooth/build'
tools=ROOT/'tools/esp-idf-tools/tools/xtensa-esp-elf/esp-14.2.0_20250730/xtensa-esp-elf/bin'
elf=build/'hyottoko_bt_probe.elf';binary=build/'hyottoko_bt_probe.bin'
symbols=subprocess.check_output([str(tools/'xtensa-esp32-elf-objdump'),'-t',str(elf)],text=True)
items={}
for address,section,size,name in re.findall(r'^([0-9a-f]+)\s+\w+\s+O\s+(\S+)\s+([0-9a-f]+)\s+(rate_coeffs|converter|converted)$',symbols,re.M):
 items[name]={'address_hex':address,'section':section,'bytes':int(size,16)}
assert items['rate_coeffs']['section']=='.flash.rodata' and items['rate_coeffs']['bytes']==49920
assert items['converter']['section']=='.dram0.bss' and items['converter']['bytes']==552
assert items['converted']['section']=='.dram0.bss' and items['converted']['bytes']==1024
obj=build/'esp-idf/main/CMakeFiles/__idf_main.dir/sample_rate.c.obj'
undefined=subprocess.check_output([str(tools/'xtensa-esp32-elf-nm'),'-u',str(obj)],text=True)
assert not any(name in undefined for name in ['__adddf3','__muldf3','__divdf3','__subdf3'])
report={'status':'XTENSA_RESOURCE_PLACEMENT_PASS','design_ready':False,'hardware_tested':False,
 'binary_bytes':binary.stat().st_size,'symbols':items,'resampler_static_ram_bytes':552+1024,
 'object_undefined_symbols':undefined.strip().splitlines(),
 'scope':'Linked ESP32 ELF placement and code dependency check; no timing/heap/stack or radio execution',
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),elf,binary,obj,ROOT/'firmware/bluetooth/main/sample_rate.c',ROOT/'firmware/bluetooth/main/sample_rate_coeffs.h']}}
(ROOT/'firmware/reports/sample-rate-target.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
