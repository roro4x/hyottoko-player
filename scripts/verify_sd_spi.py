"""Actual read-only SD protocol C driver versus a byte-level card model.
The Pico hardware polling layer is compiled separately; no physical card test.
"""
from pathlib import Path
import subprocess,json,tempfile,hashlib
ROOT=Path(__file__).resolve().parents[1]
files=[ROOT/'firmware/src/sd_spi.c',ROOT/'firmware/src/sd_spi.h',ROOT/'firmware/tests/sd_spi_test.c',Path(__file__).resolve()]
with tempfile.TemporaryDirectory(prefix='hyottoko-sd-') as t:
 binary=Path(t)/'sd-test'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'firmware/src'),str(files[0]),str(files[2]),'-o',str(binary)],check=True)
 p=subprocess.run([str(binary)],text=True,capture_output=True,check=True)
 assert not p.stderr,p.stderr
 r=json.loads(p.stdout);r.update(scope='Actual C protocol driver and byte-level card model; NOT physical SPI/card qualification',sanitizers=['address','undefined'],hardware_executed=False,source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files})
 (ROOT/'firmware/reports/sd-spi-check.json').write_text(json.dumps(r,indent=2)+'\n');print(p.stdout.strip())
