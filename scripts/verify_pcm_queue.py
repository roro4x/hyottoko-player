"""Real C SPSC queue with sanitizers, concurrency, and MP3-derived PCM identity."""
from pathlib import Path
import subprocess,tempfile,json,array,hashlib
ROOT=Path(__file__).resolve().parents[1];src=ROOT/'firmware/src';reportdir=ROOT/'firmware/reports'
with tempfile.TemporaryDirectory(prefix='hyottoko-pcm-') as temp:
 t=Path(temp);binary=t/'pcm-queue';decoder=t/'reference-decoder'
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'firmware/third_party/minimp3'),str(ROOT/'firmware/bringup/decoder_probe.c'),'-o',str(decoder)],check=True)
 subprocess.run(['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-pthread','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(src),str(src/'pcm_queue.c'),str(ROOT/'firmware/tests/pcm_queue_test.c'),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True)
 cases=[]
 for fixture in json.loads((ROOT/'firmware/fixtures/manifest.json').read_text()):
  name=fixture['name'];reference=t/(name+'.pcm');out=t/(name+'-stereo.pcm')
  subprocess.run([str(decoder),str(ROOT/'firmware/fixtures'/(name+'.mp3')),str(reference)],capture_output=True,check=True)
  subprocess.run([str(binary),str(reference),str(out),str(fixture['channels'])],capture_output=True,check=True)
  pcm=array.array('h');pcm.frombytes(reference.read_bytes())
  expected=reference.read_bytes() if fixture['channels']==2 else array.array('h',[s for v in pcm for s in [v,v]]).tobytes()
  assert out.read_bytes()==expected,name
  cases.append({'fixture':name,'stereo_frames':len(expected)//4,'output_sha256':hashlib.sha256(expected).hexdigest()})
 files=[src/'pcm_queue.c',src/'pcm_queue.h',ROOT/'firmware/tests/pcm_queue_test.c',ROOT/'firmware/bringup/decoder_probe.c',ROOT/'firmware/third_party/minimp3/minimp3.h',Path(__file__).resolve()]
 report={'status':'PASS','scope':'Actual C queue/packing, pthread SPSC stress, ASan/UBSan, MP3-decoded PCM byte identity; NOT hardware DMA timing','concurrent_blocks':12000,'sanitizers':['address','undefined'],'fixtures':cases,'source_sha256':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files},'limitations':['No SD streaming','No DMA/PIO hardware execution','One producer/one consumer only; reset must be quiescent']}
 (reportdir/'pcm-queue-check.json').write_text(json.dumps(report,indent=2)+'\n')
 print('PASS:4 decoded MP3 fixtures preserve stereo PCM byte identity through actual queue; mono duplicated.')
