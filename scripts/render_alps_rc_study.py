"""Native PCB copper/pad preview of five RC channels; no mechanical interpretation."""
from pathlib import Path
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Polygon
from sexp import loads,children,child

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-rc-study'
t=loads((OUT/'hyottoko-alps-rc.kicad_pcb').read_text());fig,ax=plt.subplots(figsize=(12,3.5),layout='constrained')
for s in children(t,'segment'):
 if child(s,'layer')[1]!='F.Cu':continue
 x,y=map(float,child(s,'start')[1:]);X,Y=map(float,child(s,'end')[1:])
 if max(y,Y)<44 or min(y,Y)>53.5:continue
 n=child(s,'net')[1];c='#c0266a' if '_SW_N' in n else '#b45309' if n.startswith('KEY_') else '#a7b2bb'
 ax.plot([x,X],[y,Y],color=c,linewidth=float(child(s,'width')[1])*4,zorder=1)
for f in children(t,'footprint'):
 props={p[1]:p[2] for p in children(f,'property')};ref=props['Reference']
 if ref not in ['SW3','SW4','SW5','SW6','SW7','R32','R33','R34','R35','R36']:continue
 a=child(f,'at');x,y=map(float,a[1:3]);theta=math.radians(float(a[3]) if len(a)>3 else 0)
 def transform(dx,dy):return x+dx*math.cos(theta)+dy*math.sin(theta),y-dx*math.sin(theta)+dy*math.cos(theta)
 for p in children(f,'pad'):
  dx,dy=map(float,child(p,'at')[1:3]);w,h=map(float,child(p,'size')[1:3]);n=child(p,'net')[1]
  c='#0f766e' if n=='GND' else '#c0266a' if '_SW_N' in n else '#b45309'
  xy=[transform(dx+u,dy+v) for u,v in [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]]
  ax.add_patch(Polygon(xy,color=c,zorder=2))
 if ref.startswith('SW'):
  ax.add_patch(Rectangle((x-2.1,y-1.6),4.2,3.2,fill=False,ec='#374151',lw=.8))
  ax.text(x,y+2.0,ref,ha='center',fontsize=9)
 else:
  ax.text(x,y-.75,ref+'\n330Ω',ha='center',fontsize=8)
ax.set(xlim=(1,47.3),ylim=(53.5,44),xlabel='KiCad X, мм',ylabel='Y, мм',
 title='Пять RC-каналов: GPIO → 330 Ом → кнопка ALPS; схема и PCB сверены')
ax.set_aspect('equal');ax.grid(alpha=.1)
for ext in ['png','svg']:fig.savefig(OUT/('rc-board-preview.'+ext),dpi=180)
