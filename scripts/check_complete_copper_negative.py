"""Isolated-process negative graph probes; the saved source PCB is untouched."""
from pathlib import Path
import hashlib,json,sys,subprocess
import pcbnew as k
ROOT=Path(__file__).resolve().parents[1];PCB=ROOT/'hardware/layout-study/hyottoko-xy-study.kicad_pcb'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pads(b):return {f.GetReference():f for f in b.GetFootprints()}
def physical(fps,ref,no):return next(p for p in fps[ref].Pads() if p.GetNumber()==no)
def seen_from(b,ref,no):
 b.BuildConnectivity();c=b.GetConnectivity();fps=pads(b);todo=[physical(fps,ref,no)];seen=set()
 while todo:
  x=todo.pop();uid=x.m_Uuid.AsString()
  if uid in seen:continue
  seen.add(uid);todo.extend(c.GetConnectedItems(x))
 return seen
before=sha(PCB)
if len(sys.argv)>1:
 probe=sys.argv[1];b=k.LoadBoard(str(PCB));fps=pads(b)
 if probe in ['R25','U1']:
  ref,no,root_ref,root_no=('R25','2','R13','2') if probe=='R25' else ('U1','4','U2','7')
  target=physical(fps,ref,no);uid=target.m_Uuid.AsString();net=target.GetNetname();v=target.GetPosition();xy=k.VECTOR2I(v.x,v.y)
  assert uid in seen_from(b,root_ref,root_no)
  removed=0
  for t in list(b.GetTracks()):
   if t.Type()==k.PCB_TRACE_T and t.GetNetname()==net and (t.GetStart()==xy or t.GetEnd()==xy):b.Remove(t);removed+=1
  assert removed and uid not in seen_from(b,root_ref,root_no)
  result={'probe':'remove pad escape','target':[ref,no],'root':[root_ref,root_no],'unchanged_netname':net,'removed_segments':removed,'result':'DISCONNECTED_DETECTED'}
 else:
  assert probe=='orphan';root=physical(fps,'U2','9');net=root.GetNetname();code=root.GetNetCode();t=k.PCB_TRACK(b)
  t.SetStart(k.VECTOR2I(k.FromMM(30),k.FromMM(50)));t.SetEnd(k.VECTOR2I(k.FromMM(30.5),k.FromMM(50)))
  t.SetLayer(k.F_Cu);t.SetWidth(k.FromMM(.2));t.SetNetCode(code);b.Add(t);uid=t.m_Uuid.AsString()
  assert uid not in seen_from(b,'U2','9')
  result={'probe':'add isolated same-net track','unchanged_netname':net,'result':'ISOLATED_TRACK_DETECTED'}
 assert sha(PCB)==before
 print(json.dumps(result));sys.exit(0)
checks=[]
for probe in ['R25','U1','orphan']:
 result=subprocess.run([sys.executable,str(Path(__file__).resolve()),probe],capture_output=True,text=True,cwd=str(ROOT))
 assert result.returncode==0,(probe,result.stderr,result.stdout)
 checks.append(json.loads(result.stdout.splitlines()[-1]))
assert sha(PCB)==before
paths=[Path(__file__),PCB,ROOT/'scripts/check_pcb_power_layout.py']
r={'status':'PHYSICAL_CONNECTIVITY_NEGATIVE_PROBES_PASS','saved_board_unchanged':True,'hardware_tested':False,
 'scope':'Three isolated native-process in-memory graph probes; not electrical, RF or manufacturing validation','checks':checks,
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in paths}}
(ROOT/'hardware/layout-study/complete-copper-negative-check.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'status':r['status'],'probes':len(checks),'saved_board_unchanged':True},indent=2))
