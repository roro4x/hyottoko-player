"""Draw saved native copper and pad geometry around the two changed regions."""
from pathlib import Path
import json,hashlib,math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon,Circle
from sexp import loads,children,child
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/pwm-draft';pcb=OUT/'hyottoko-player-draft.kicad_pcb'
t=loads(pcb.read_text());meta=json.loads((OUT/'variant-input.json').read_text());new={r['uuid'] for r in meta['new_tracks']}
fig,axes=plt.subplots(1,2,figsize=(12,6),gridspec_kw={'width_ratios':[1.4,1]},layout='constrained')
colors={'VSYS':'#b45309','REG_VINA':'#0284c7','GND':'#b0b8bc','+3V3':'#be185d','CHARGE_N':'#7c3aed','VBUS':'#b45309'}
for ax,box in zip(axes,[(22,29,24,34),(38.5,43,9.5,13.5)]):
 x0,x1,y0,y1=box
 for tr in children(t,'segment'):
  a=child(tr,'start');b=child(tr,'end');x,y=float(a[1]),float(a[2]);X,Y=float(b[1]),float(b[2])
  if max(x,X)<x0 or min(x,X)>x1 or max(y,Y)<y0 or min(y,Y)>y1:continue
  layer=child(tr,'layer')[1]
  if layer not in ['F.Cu','In2.Cu']:continue
  net=child(tr,'net')[1];isnew=child(tr,'uuid')[1] in new
  if layer=='In2.Cu' and not isnew:continue
  ax.plot([x,X],[y,Y],color=colors.get(net,'#d1d5db'),lw=float(child(tr,'width')[1])*6,
   ls='--' if layer=='In2.Cu' else '-',alpha=1 if isnew else .65,zorder=2 if isnew else 1)
 for fp in children(t,'footprint'):
  pos=child(fp,'at');x,y=map(float,pos[1:3]);ref=next(p[2] for p in children(fp,'property') if p[1]=='Reference')
  if not(x0-2<x<x1+2 and y0-2<y<y1+2):continue
  theta=math.radians(float(pos[3]) if len(pos)>3 else 0)
  def xy(dx,dy):return x+dx*math.cos(theta)+dy*math.sin(theta),y-dx*math.sin(theta)+dy*math.cos(theta)
  for p in children(fp,'pad'):
   layers=child(p,'layers')[1:]
   if 'F.Cu' not in layers:continue
   at=child(p,'at');dx,dy=map(float,at[1:3]);w,h=map(float,child(p,'size')[1:3]);angle=math.radians(float(at[3]) if len(at)>3 else 0)
   # KiCad pad orientation includes the footprint angle in saved pad metadata.
   center=xy(dx,dy);rot=-angle
   points=[(center[0]+u*math.cos(rot)-v*math.sin(rot),center[1]+u*math.sin(rot)+v*math.cos(rot)) for u,v in [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]]
   net=child(p,'net');net=net[1] if net else ''
   ax.add_patch(Polygon(points,fc=colors.get(net,'#94a3b8'),ec='white',lw=.3,zorder=3))
  if ref in ['U3','C5','R7','L1','C1']:ax.text(x,y,ref,ha='center',va='center',fontsize=9,color='#111827',bbox={'facecolor':'white','alpha':.8,'edgecolor':'none','pad':1},zorder=5)
 for v in children(t,'via'):
  at=child(v,'at');x,y=map(float,at[1:3])
  if not(x0<=x<=x1 and y0<=y<=y1):continue
  r=float(child(v,'size')[1])/2;net=child(v,'net')[1]
  ax.add_patch(Circle((x,y),r,fc=colors.get(net,'#94a3b8'),ec='#111827',lw=.5,zorder=4));ax.add_patch(Circle((x,y),float(child(v,'drill')[1])/2,fc='white',zorder=4))
 ax.set(xlim=(x0,x1),ylim=(y1,y0),xlabel='KiCad X, мм',ylabel='Y, мм');ax.set_aspect('equal');ax.grid(alpha=.12)
axes[0].set_title('U3.7 → VSYS; C5 сдвинут на0,5 мм')
axes[0].annotate('Новый переход\nPS/SYNC',xy=(25.5,30.05),xytext=(23.2,28.9),arrowprops={'arrowstyle':'->'},fontsize=8)
axes[1].set_title('Переход VBUS поднят на0,05 мм')
axes[1].annotate('Запас до пасты C1\n0,125 мм',xy=(40.75,10.35),xytext=(41.5,10.0),arrowprops={'arrowstyle':'->'},fontsize=8)
fig.suptitle('Нативные дорожки и площадки; внутренняя новая дорожка показана пунктиром\nПлощадки показаны прямоугольниками по размерам, скругления не воспроизводятся',fontsize=11)
for ext in ['png','svg']:fig.savefig(OUT/('pwm-layout.'+ext),dpi=170)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
(OUT/'preview-check.json').write_text(json.dumps({'design_ready':False,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),pcb,OUT/'variant-input.json']}},indent=2)+'\n')
