"""Read-only independent Apple FAT check; MBR image checked via partition view."""
from pathlib import Path
import json,hashlib,subprocess
R=Path(__file__).resolve().parents[1];OUT=R/'firmware/artifacts/stm32-fatfs-images'
meta=json.loads((OUT/'manifest.json').read_text());cases=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for image in meta['images']:
    path=R/image['path'];before=sha(path);assert before==image['sha256']
    view=path
    if image['partition_base']:
        view=path.with_name(path.stem+'-volume.img')
        with path.open('rb') as src,view.open('wb') as dst:
            src.seek(image['partition_base']*512);size=path.stat().st_size-src.tell();dst.truncate(size)
            while True:
                chunk=src.read(65536)
                if not chunk:break
                if any(chunk):dst.write(chunk)
                else:dst.seek(len(chunk),1)
    command=['/sbin/fsck_msdos','-n',str(view)]
    result=subprocess.run(command,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr
    assert sha(path)==before
    cases.append(dict(image=image['path'],view=str(view.relative_to(R)),command=command,result='PASS',output=result.stdout+result.stderr,canonical_image_unchanged=True))
(OUT/'independent-check.json').write_text(json.dumps(dict(status='READ_ONLY_NATIVE_FSCK_PASS',cases=cases),indent=2)+'\n')
print('3 filesystem volumes: native read-only fsck PASS; canonical images unchanged')
