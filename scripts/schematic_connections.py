"""Read labelled wire-stub connectivity for off-board symbols in generated sheets.
Only unrotated, unit-1 symbols and explicit wire endpoints are supported. Use the
native KiCad netlist for board circuits; this helper cannot replace a general ERC.
"""
from sexp import children,child

def labelled_pins(sch,reference):
 symbol=next(s for s in children(sch,'symbol') if any(p[1]=='Reference' and p[2]==reference for p in children(s,'property')))
 definition=next(s for s in children(child(sch,'lib_symbols'),'symbol') if s[1]==child(symbol,'lib_id')[1])
 graph={}
 def point(x):return tuple(round(float(v),4) for v in x[1:3])
 for wire in children(sch,'wire'):
  a,b=[point(x) for x in children(child(wire,'pts'),'xy')]
  graph.setdefault(a,set()).add(b);graph.setdefault(b,set()).add(a)
 labels={point(child(label,'at')):label[1] for label in children(sch,'global_label')}
 sx,sy=map(float,child(symbol,'at')[1:3]);assert float(child(symbol,'at')[3])==0
 result={}
 for unit in children(definition,'symbol'):
  for pin in children(unit,'pin'):
   px,py=map(float,child(pin,'at')[1:3]);todo=[(round(sx+px,4),round(sy-py,4))];seen=set();nets=set()
   while todo:
    p=todo.pop()
    if p in seen:continue
    seen.add(p)
    if p in labels:nets.add(labels[p])
    todo.extend(graph.get(p,set())-seen)
   assert len(nets)==1,(reference,child(pin,'number')[1],nets)
   result[child(pin,'number')[1]]=nets.pop()
 return result
