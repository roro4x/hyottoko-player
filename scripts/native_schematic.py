"""Small native KiCad builder for the wired review schematic.

Uses installed KiCad symbols, no remote component catalogue or catalogue UUIDs.
All pins are explicit; missing pins are NC, never guessed to be ground.
"""
from pathlib import Path
import copy,json,uuid
from sexp import Atom as A,loads,dumps,children,child
LIBS=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')
cache={}
def form(text):return loads(text)
def native(lib,name):
    if lib not in cache:cache[lib]={s[1]:s for s in children(loads((LIBS/(lib+'.kicad_sym')).read_text()),'symbol')}
    s=copy.deepcopy(cache[lib][name]);base=child(s,'extends')
    if not base:return s
    parent=native(lib,base[1]);parent[1]=name
    for sub in children(parent,'symbol'):sub[1]=sub[1].replace(base[1]+'_',name+'_')
    props={p[1]:p for p in children(s,'property')}
    parent=[x for x in parent if not(isinstance(x,list) and x and x[0]=='property' and x[1] in props)]
    parent.extend(props.values());return parent

class Sheet:
    def __init__(self,project,key,title,custom=None):
        self.project=project;self.key=key;self.custom=custom or {};self.parts=[];self.inserted=set()
        self.sch=form(f'(kicad_sch (version 20260306) (generator "hyottoko-wired-generator") (uuid "{self.uid("root")}") (paper "A3") (title_block (title {json.dumps(title)}) (date "2026-10-21") (rev "B-controller-01") (company "Hyottoko / REVIEW DRAFT") (comment 1 "Not released for fabrication: parts, power and mechanical qualification open")) (lib_symbols))')
    def uid(self,s):return str(uuid.uuid5(uuid.NAMESPACE_URL,'hyottoko/'+self.project+'/'+self.key+'/'+s))
    def add(self,ref,libid,value,x,y,nets,fp='',mpn='',status='Exact MPN and procurement pending',in_bom=True,datasheet=None):
        lib,name=libid.split(':');ls=copy.deepcopy(self.custom[name]) if lib=='Hyottoko' else native(lib,name);ls[1]=libid
        if libid not in self.inserted:child(self.sch,'lib_symbols').append(ls);self.inserted.add(libid)
        s=form(f'(symbol (lib_id {json.dumps(libid)}) (at {x} {y} 0) (unit 1) (in_bom {"yes" if in_bom else "no"}) (on_board yes) (dnp no) (uuid "{self.uid(ref)}"))')
        pins=[p for sub in children(ls,'symbol') if sub[1].endswith(('_0_1','_1_1','_1_0','_0_0')) for p in children(sub,'pin')]
        big=len(pins)>20
        doc=datasheet if datasheet is not None else next((p[2] for p in children(ls,'property') if p[1]=='Datasheet'),'')
        for k,v,hide in [('Reference',ref,False),('Value',value,False),('Footprint',fp,True),('MPN',mpn,True),('Qualification',status,True),('Datasheet',doc,True)]:
            fx=form('(effects (font (size 1.1 1.1)) (justify left))')
            if hide:fx.append(form('(hide yes)'))
            px=x-25.4 if big else x+6.35
            py=y-48.26+(0 if k=='Reference' else 2.54) if big else y+(-1.27 if k=='Reference' else 1.27)
            if libid.startswith('Connector') and len(pins)>6:
                px=x-5.08;py=y+(-20.32 if k=='Reference' else -17.78)
            s.append([A('property'),k,v,[A('at'),px,round(py,4),0],fx])
        s.append(form(f'(instances (project "{self.project}" (path "/{self.uid("root")}" (reference "{ref}") (unit 1))))'))
        assigned={};used={}
        for p in pins:
            no=str(child(p,'number')[1]);net=nets.get(no);assigned[no]=net
            at=child(p,'at');px=round(x+float(at[1]),4);py=round(y-float(at[2]),4)
            s.append(form(f'(pin "{no}" (uuid "{self.uid(ref+"pin"+no)}"))'))
            if (px,py) in used:
                assert used[(px,py)]==net,(ref,no,'stacked pins differ');continue
            used[(px,py)]=net
            if net is None:self.sch.append(form(f'(no_connect (at {px} {py}) (uuid "{self.uid(ref+"nc"+no)}"))'));continue
            dx,dy={0:(-5.08,0),180:(5.08,0),90:(0,5.08),270:(0,-5.08)}[int(at[3])]
            ex,ey=round(px+dx,4),round(py+dy,4)
            self.sch.append(form(f'(wire (pts (xy {px} {py}) (xy {ex} {ey})) (stroke (width 0) (type default)) (uuid "{self.uid(ref+"wire"+no)}"))'))
            ang=0 if dx<0 else 180;justify='right' if dx<0 else 'left'
            self.sch.append(form(f'(global_label {json.dumps(net)} (shape passive) (at {ex} {ey} {ang}) (effects (font (size 0.9 0.9)) (justify {justify})) (uuid "{self.uid(ref+"label"+no)}"))'))
        self.sch.append(s)
        self.parts.append(dict(reference=ref,value=value,mpn=mpn,footprint=fp,qualification=status,pins=assigned,in_bom=in_bom))
    def note(self,text,x,y):
        self.sch.append(form(f'(text {json.dumps(text)} (at {x} {y} 0) (effects (font (size 1.1 1.1)) (justify left)) (uuid "{self.uid(text)}"))'))
    def write(self,path):
        self.sch.append(form('(sheet_instances (path "/" (page "1")))'));self.sch.append(form('(embedded_fonts no)'))
        path.write_text(dumps(self.sch)+'\n')
