"""Small S-expression reader for local KiCad libraries; strings preserve escapes."""
import re,json
class Atom(str): pass
def loads(text):
 tokens=re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+',text)
 pos=0
 def parse():
  nonlocal pos
  t=tokens[pos];pos+=1
  if t=='(':
   out=[]
   while tokens[pos]!=')': out.append(parse())
   pos+=1; return out
  if t.startswith('"'): return json.loads(t)
  return Atom(t)
 return parse()
def dumps(x):
 if isinstance(x,list): return '('+' '.join(dumps(i) for i in x)+')'
 if isinstance(x,Atom): return str(x)
 if isinstance(x,str): return json.dumps(x,ensure_ascii=False)
 return str(x)
def children(x,name): return [i for i in x if isinstance(i,list) and i and i[0]==name]
def child(x,name): return next(iter(children(x,name)),None)
