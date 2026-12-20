"""Synchronous ngspice shared-library runner using the installed KiCad engine.
No ideal substitute for a missing vendor model is inserted by this runner.
"""
from pathlib import Path
import argparse,ctypes,json,time,hashlib

parser=argparse.ArgumentParser()
parser.add_argument('deck',type=Path)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--vectors',nargs='+',required=True)
args=parser.parse_args()
deck=args.deck.resolve();output=args.output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
output.unlink(missing_ok=True)
library=Path('/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib')
engine=ctypes.CDLL(str(library))
messages=[];exit_events=[]
logpath=output.with_suffix('.log');log=logpath.open('w')
@ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_void_p)
def send_char(message,ident,user):
 text=message.decode(errors='replace');log.write(text+'\n');log.flush();messages.append(text)
 return 0
@ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_bool,ctypes.c_bool,ctypes.c_int,ctypes.c_void_p)
def controlled_exit(status,immediate,quit_requested,ident,user):
 exit_events.append({'status':status,'immediate':bool(immediate),'quit':bool(quit_requested)})
 return 0
engine.ngSpice_Init.argtypes=[ctypes.c_void_p]*7
engine.ngSpice_Init.restype=ctypes.c_int
assert engine.ngSpice_Init(ctypes.cast(send_char,ctypes.c_void_p),None,
                          ctypes.cast(controlled_exit,ctypes.c_void_p),None,None,None,None)==0
engine.ngSpice_Command.argtypes=[ctypes.c_char_p];engine.ngSpice_Command.restype=ctypes.c_int
def command(text):
 log.write('COMMAND '+text+'\n');log.flush()
 return engine.ngSpice_Command(text.encode())
started=time.monotonic()
command('version')
for module in sorted(Path('/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/ngspice').glob('*.cm')):
 command('codemodel '+str(module))
command('set ngbehavior=ps')
command('set noaskquit')
command('set wr_singlescale')
command('set wr_vecnames')
command('set numdgt=12')
print('Loading',deck,flush=True)
load_status=command('source '+str(deck))
print('Running transient analysis',flush=True)
run_status=command('run') if not exit_events else -1
write_status=command('wrdata '+str(output)+' '+' '.join(args.vectors)) if not exit_events else -1
errors=[m for m in messages if any(s in m.lower() for s in ['error','fatal','timestep too small','doanalyses:','unknown subckt'])]
report={'deck':str(deck),'deck_sha256':hashlib.sha256(deck.read_bytes()).hexdigest(),
        'engine':str(library),'engine_sha256':hashlib.sha256(library.read_bytes()).hexdigest(),'elapsed_s':time.monotonic()-started,
        'command_status':{'load':load_status,'run':run_status,'write':write_status},
        'controlled_exit_events':exit_events,'error_messages':errors,
        'output_exists':output.exists(),'output_sha256':hashlib.sha256(output.read_bytes()).hexdigest() if output.exists() else None,'vectors':args.vectors,
        'scope':'Execution evidence only; output acceptance and model applicability require separate review'}
output.with_suffix('.execution.json').write_text(json.dumps(report,indent=2)+'\n')
log.close()
print(json.dumps(report,indent=2),flush=True)
raise SystemExit(bool(errors or exit_events or not output.exists()))
