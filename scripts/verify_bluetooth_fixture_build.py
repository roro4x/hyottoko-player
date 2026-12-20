"""Compile alternate flash-fixture source branch with the real ESP32 flags."""
from pathlib import Path
import json,shlex,subprocess,tempfile,hashlib
r=Path(__file__).resolve().parents[1]
commands=json.loads((r/'firmware/bluetooth/build/compile_commands.json').read_text())
entry=next(e for e in commands if Path(e['file']).name=='audio_source.c')
args=entry.get('arguments') or shlex.split(entry['command'])
with tempfile.TemporaryDirectory(prefix='hyottoko-bt-fixture-') as d:
 args[args.index('-o')+1]=str(Path(d)/'fixture.obj')
 args.insert(1,'-DCONFIG_HYOTTOKO_FLASH_FIXTURE=1')
 subprocess.run(args,cwd=entry['directory'],check=True)
report={'status':'PASS','scope':'Xtensa compile of alternate source branch only; not linked or executed',
 'audio_source_sha256':hashlib.sha256((r/'firmware/bluetooth/main/audio_source.c').read_bytes()).hexdigest(),
 'vectors_sha256':hashlib.sha256((r/'firmware/fixtures/vectors.h').read_bytes()).hexdigest()}
(r/'firmware/reports/bluetooth-fixture-compile.json').write_text(json.dumps(report,indent=2)+'\n')
print('ESP32 alternate flash-fixture source branch compile PASS')
