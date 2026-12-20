"""Plot native measured lower shell lands; not a 3D connector rendering."""
from pathlib import Path
import json,hashlib,os
os.environ.setdefault('MPLCONFIGDIR','/tmp/hyottoko-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/blocks/usb/hirose-study';r=json.loads((OUT/'comparison.json').read_text())
for name,h in r['source_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
fig,axes=plt.subplots(1,2,figsize=(11,7),layout='constrained')
for ax,name,label in zip(axes,['edge-0.2','edge-0.2-shell-1.0'],['Каталожная площадка 1,10 мм','Изменённая площадка 1,00 мм']):
 row=next(x for x in r['variants'] if x['variant']==name);p=row['lower_shell_positive_x_pad'];cx,cy=[x-20 for x in p['center_mm']];w,h=p['size_mm'];dw,dh=p['drill_mm'];edge=4.675
 ax.axvspan(edge,6.4,color='#eef1e9');ax.axvspan(edge,edge+.2,color='#f0b4ad',alpha=.55,label='Зона отступа 0,20 мм')
 ax.axvline(edge,color='#334e39',lw=2,label='Кромка собственного выреза')
 ax.add_patch(FancyBboxPatch((cx-w/2,cy-h/2),w,h,boxstyle=f'round,pad=0,rounding_size={w/2}',facecolor='#d8af55',edgecolor='#86621f',lw=1.5))
 ax.add_patch(FancyBboxPatch((cx-dw/2,cy-dh/2),dw,dh,boxstyle=f'round,pad=0,rounding_size={dw/2}',facecolor='white',edgecolor='#333333',lw=1.2))
 x=cx-w/2;ax.annotate('',xy=(edge,-1.4),xytext=(x,-1.4),arrowprops={'arrowstyle':'<->','color':'#333333','lw':1})
 ax.plot([x,x],[-1.25,-1.5],color='#333333',lw=.7)
 ax.text((edge+x)/2,-1.6,f"{row['nominal_lower_shell_edge_gap_mm']:.3f} мм",ha='center',fontsize=11)
 ax.set(xlim=(4.2,6.3),ylim=(1.65,-1.9),aspect='equal',xlabel='X, мм',ylabel='Y, мм',title=label+f"\nDRC при 0,20 мм: {row['native_drc_errors']} ошибок")
 ax.text(5.25,1.45,f"Кольцо: {row['nominal_minimum_lower_shell_annular_ring_mm']:.2f} мм номинально",ha='center',fontsize=10)
 ax.grid(alpha=.13)
handles,labels=axes[0].get_legend_handles_labels()
fig.legend(handles,labels,loc='outside lower center',ncol=2,fontsize=9)
fig.suptitle('Hirose CX90M-16P: сравнение меди у нижнего крепёжного паза\nИзменённая площадка выходит за рекомендацию каталога; пайка и 3D-посадка не подтверждены',fontsize=12)
for ext in ['png','svg']:fig.savefig(OUT/('shell-land-comparison.'+ext),dpi=170)
plt.close(fig)
print('Native-measurement comparison saved')
