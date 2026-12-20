"""Explicit nominal physical stackup, kept distinct from factory qualification."""
from pathlib import Path
import json,hashlib
from sexp import loads,dumps,child
ROOT=Path(__file__).resolve().parents[1]
PROFILE=ROOT/'hardware/stackup-study/stackup.json'
def profile():
 p=json.loads(PROFILE.read_text())
 assert abs(sum(a['thickness_mm'] for a in p['layers'])-p['cad_stack_sum_mm'])<1e-8
 source=ROOT/p['source_snapshot']
 assert hashlib.sha256(source.read_bytes()).hexdigest()==p['source_snapshot_sha256']
 assert p['design_ready'] is False
 return p
def apply_stackup(path,k):
 """Use file format for stackup because pcbnew SWIG exposes no typed setters."""
 p=profile();f=loads(path.read_text());setup=child(f,'setup')
 old=child(setup,'stackup')
 if old is not None:setup.remove(old)
 stack=loads('(stackup)')
 for a in p['layers']:
  item=loads('(layer '+json.dumps(a['name'])+' (type '+json.dumps(a['type'])+') (thickness '+str(a['thickness_mm'])+'))')
  if 'material' in a:
   item += [loads('(material '+json.dumps(a['material'])+')'),loads('(epsilon_r '+str(a['epsilon_r'])+')'),loads('(loss_tangent '+('0' if 'Mask' in a['name'] else '.02')+')')]
  if 'Mask' in a['name']:item.append(loads('(color "Green")'))
  stack.append(item)
 stack += [loads('(copper_finish "ENIG")'),loads('(dielectric_constraints no)')]
 setup.insert(1,stack)
 child(child(f,'general'),'thickness')[1]=p['cad_stack_sum_mm']
 path.write_text(dumps(f)+'\n')
 board=k.LoadBoard(str(path));assert board.GetCopperLayerCount()==4
 assert abs(k.ToMM(board.GetDesignSettings().GetBoardThickness())-p['cad_stack_sum_mm'])<1e-6
 k.SaveBoard(str(path),board)
 actual=loads(path.read_text());s=child(child(actual,'setup'),'stackup')
 parsed={a[1]:float(child(a,'thickness')[1]) for a in s[1:] if a[0]=='layer'}
 assert parsed=={a['name']:a['thickness_mm'] for a in p['layers']},parsed
 return p
