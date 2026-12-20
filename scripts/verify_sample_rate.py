"""Sanitizer contracts plus signal measurements of the actual C converter."""
from pathlib import Path
import ctypes as C,subprocess,tempfile,json,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1];MAIN=ROOT/'firmware/bluetooth/main'
class State(C.Structure):
 _fields_=[('history',(C.c_int16*2)*128),('input_frames',C.c_uint64),('output_frames',C.c_uint64),('source_index',C.c_uint64),('rate',C.c_uint32),('phase',C.c_uint32),('channels',C.c_uint),('ended',C.c_bool)]
with tempfile.TemporaryDirectory(prefix='hyottoko-rate-') as tmp:
 tmp=Path(tmp);flags=['clang','-std=c11','-Wall','-Wextra','-Werror','-I'+str(MAIN)]
 exe=tmp/'contracts'
 subprocess.run(flags+['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer',str(MAIN/'sample_rate.c'),str(ROOT/'firmware/tests/sample_rate_test.c'),'-lm','-o',str(exe)],check=True)
 contracts=subprocess.run([str(exe)],capture_output=True,text=True,check=True,timeout=60);print(contracts.stdout.strip())
 dylib=tmp/'sample_rate.dylib'
 subprocess.run(flags+['-O2','-shared','-fPIC',str(MAIN/'sample_rate.c'),'-o',str(dylib)],check=True)
 lib=C.CDLL(str(dylib));ptr=C.POINTER(C.c_int16)
 lib.sample_rate_init.argtypes=[C.POINTER(State),C.c_uint,C.c_uint];lib.sample_rate_init.restype=C.c_bool
 lib.sample_rate_process.argtypes=[C.POINTER(State),ptr,C.c_size_t,C.POINTER(C.c_size_t),ptr,C.c_size_t,C.c_bool];lib.sample_rate_process.restype=C.c_size_t
 lib.sample_rate_finished.argtypes=[C.POINTER(State)];lib.sample_rate_finished.restype=C.c_bool
 def convert(rate,x):
  x=np.ascontiguousarray(x,dtype=np.int16);s=State();assert lib.sample_rate_init(C.byref(s),rate,1)
  expected=(len(x)*44100+rate-1)//rate;out=np.zeros((expected+256,2),dtype=np.int16);fed=written=0
  while fed<len(x):
   used=C.c_size_t();n=lib.sample_rate_process(C.byref(s),C.cast(x.ctypes.data+fed*2,ptr),len(x)-fed,C.byref(used),C.cast(out.ctypes.data+written*4,ptr),expected+256-written,False)
   assert used.value or n;fed+=used.value;written+=n
  while not lib.sample_rate_finished(C.byref(s)):
   used=C.c_size_t();n=lib.sample_rate_process(C.byref(s),None,0,C.byref(used),C.cast(out.ctypes.data+written*4,ptr),expected+256-written,True);written+=n
   assert n or lib.sample_rate_finished(C.byref(s))
  assert written==expected and np.array_equal(out[:written,0],out[:written,1])
  return out[:written,0].astype(float)
 def tone(rate,f):return np.rint(12000*np.sin(2*np.pi*f*np.arange(rate)/rate)).astype(np.int16)
 def amplitude(y,f):
  n=np.arange(11025,33075);return abs(2*np.dot(y[n],np.exp(-2j*np.pi*f*n/44100))/len(n))
 results=[]
 for rate in [8000,11025,12000,16000,22050,24000,32000,44100,48000]:
  for f in sorted(set([1000,int(rate*.35)//100*100])):
   y=convert(rate,tone(rate,f));n=np.arange(11025,33075)
   ref=12000*np.sin(2*np.pi*f*n/44100)
   gain=20*np.log10(amplitude(y,f)/12000)
   snr=20*np.log10(np.sqrt(np.mean(ref*ref))/max(1e-12,np.sqrt(np.mean((y[n]-ref)**2))))
   assert abs(gain)<.1,(rate,f,gain)
   assert snr>60,(rate,f,snr)
   results.append({'source_hz':rate,'tone_hz':f,'gain_error_db':float(gain),'snr_vs_ideal_db':float(snr)})
 stop=convert(48000,tone(48000,23000));alias=amplitude(stop,21100)
 rejection=20*np.log10(12000/max(alias,1e-12));assert rejection>60,rejection
 up=convert(8000,tone(8000,1000));image=amplitude(up,7000)
 image_rejection=20*np.log10(12000/max(image,1e-12));assert image_rejection>60,image_rejection
paths=[Path(__file__),ROOT/'scripts/generate_sample_rate_coeffs.py',ROOT/'firmware/tests/sample_rate_test.c']+[MAIN/n for n in ['sample_rate.c','sample_rate.h','sample_rate_coeffs.h']]
report={'status':'HOST_SIGNAL_AND_CONTRACT_PASS','design_ready':False,'hardware_tested':False,
 'scope':'Actual C module on host; ASan/UBSan boundary/chunk/EOF tests plus synthetic-tone measurements; not Xtensa runtime, MP3 compatibility, SD or radio proof',
 'state_bytes':C.sizeof(State),'coefficient_flash_bytes':2*65*96*4,'output_hz':44100,
 'criteria':{'passband_gain_error_max_db':.1,'passband_snr_min_db':60,'tested_alias_and_image_rejection_min_db':60},
 'measurements':results,'48k_23khz_alias_rejection_db':float(rejection),'8k_7khz_image_rejection_db':float(image_rejection),
 'contracts':contracts.stdout.strip(),
 'algorithm_reference':'https://www.dsprelated.com/freebooks/pasp/Windowed_Sinc_Interpolation.html',
 'limits':['Test tones do not prove all signals or audible transparency','Alias/image figures measure specific tone bins, not broadband dynamic range','Clipping can occur near full scale because reconstruction filters can overshoot','48 input-frame lookahead, plus producer queue; not gapless','Realtime CPU/heap/stack on ESP32 unmeasured'],
 'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(ROOT/'firmware/reports/sample-rate-check.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'worst_snr_db':min(r['snr_vs_ideal_db'] for r in results),'max_gain_error_db':max(abs(r['gain_error_db']) for r in results),'alias_rejection_db':float(rejection),'image_rejection_db':float(image_rejection)}))
