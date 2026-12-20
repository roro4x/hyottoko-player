"""Draw native board button row and explicitly nominal Z budget, not a manufacturing drawing."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from sexp import loads, children, child

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-button-study'
tree=loads((OUT/'hyottoko-alps.kicad_pcb').read_text())
fig,(ax,detail)=plt.subplots(2,1,figsize=(11,5.8),gridspec_kw={'height_ratios':[1,1.1]},layout='constrained')
ax.set_title('ALPS SKRPACE010 — отдельный PCB-вариант; 0 ошибок DRC, 50 сетей связаны',fontsize=12)
for seg in children(tree,'segment'):
 if child(seg,'layer')[1]!='F.Cu':continue
 x,y=map(float,child(seg,'start')[1:]);X,Y=map(float,child(seg,'end')[1:])
 if min(y,Y)<45.8 or max(y,Y)>53.8:continue
 ax.plot([x,X],[y,Y],color='#8a9aaa',linewidth=float(child(seg,'width')[1])*4,zorder=1)
for fp in children(tree,'footprint'):
 props={p[1]:p[2] for p in children(fp,'property')};ref=props.get('Reference')
 if ref not in ['SW3','SW4','SW5','SW6','SW7']:continue
 x,y=map(float,child(fp,'at')[1:3])
 ax.add_patch(Rectangle((x-2.1,y-1.6),4.2,3.2,fill=False,edgecolor='#374151',linewidth=1))
 for p in children(fp,'pad'):
  dx,dy=map(float,child(p,'at')[1:3]);w,h=map(float,child(p,'size')[1:3])
  color='#0f766e' if p[1] in ['3','4'] else '#be185d'
  ax.add_patch(Rectangle((x+dx-w/2,y+dy-h/2),w,h,color=color,zorder=2))
  ax.text(x+dx,y+dy,p[1],ha='center',va='center',fontsize=7,color='white',zorder=3)
 ax.text(x,y-2.05,ref,ha='center',fontsize=9)
ax.set(xlim=(1,44),ylim=(53.7,45.9),ylabel='KiCad Y, мм');ax.set_aspect('equal');ax.grid(alpha=.12)
detail.set_title('Номинальный разрез: кнопка помещается, прежний толкатель несовместим',fontsize=11)
for x in [-3,2.2]:detail.add_patch(Rectangle((x,4.5),.8,.4,color='#d1d5db'))
detail.add_patch(Rectangle((-2.1,1.62),4.2,1.8,facecolor='#9ca3af'))
detail.add_patch(Rectangle((-1.1,3.42),2.2,.7,facecolor='#0f766e'))
detail.add_patch(Rectangle((-2,3.17),4,1.63,fill=False,edgecolor='#dc2626',hatch='////',linewidth=1.2))
detail.axhline(1.52,color='#92400e',linewidth=2)
detail.annotate('',xy=(3.1,4.12),xytext=(3.1,4.5),arrowprops={'arrowstyle':'<->','color':'#374151'})
detail.text(3.35,4.31,'0,38 мм до крыши',va='center',fontsize=9)
detail.text(3.35,3.65,'Старый толкатель: пересечение 0,95 мм',color='#b91c1c',fontsize=9)
detail.text(3.35,2.75,'Новая геометрия и допуски ещё не заданы',fontsize=9)
detail.text(3.35,2.35,'F.Cu 1,52; пайка условно 0,10 мм',fontsize=9)
detail.set(xlim=(-3,12),ylim=(1.2,5.1),ylabel='Z, мм',xlabel='Условный разрез; формы упрощены, размеры номинальные')
detail.set_xticks([]);detail.grid(axis='y',alpha=.15)
for ext in ['png','svg']:fig.savefig(OUT/('button-preview.'+ext),dpi=180)
print(json.dumps({'png':str(OUT/'button-preview.png'),'drawing_scope':'Actual PCB row; nominal illustrative Z section, not exact component section'}))
