"""Actual native PCB lands and tracks against STEP contact-tail rectangles."""
from pathlib import Path
import json,hashlib,math
from sexp import loads,children,child
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Polygon,Circle,Patch
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/native-usb-cut-study'
a=json.loads((OUT/'native-assembly-check.json').read_text());c=json.loads((OUT/'native-copper-check.json').read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for rel,h in {**a['source_sha256'],**a['artifact_sha256'],**c['source_sha256']}.items():assert sha(ROOT/rel)==h,rel
color={'GND':'#368567','VBUS':'#c45a4a','CC1':'#3476ad','CC2':'#3476ad'}
fig,axes=plt.subplots(2,1,figsize=(13,7.8),layout='constrained')
for ax,asm,copper in zip(axes,a['variants'],c['variants']):
 tree=loads((OUT/asm['name']/'hyottoko-usb-cut.kicad_pcb').read_text())
 flat=next(n for n in children(tree,'gr_line') if child(n,'layer')[1]=='Edge.Cuts' and abs(float(child(n,'start')[2])-8.45)<1e-8 and abs(float(child(n,'end')[2])-8.45)<1e-8)
 edge_y=float(child(flat,'start')[2])
 ax.axhspan(edge_y,12,color='#edf1ee',zorder=0);ax.axhline(edge_y,color='#29333c',lw=1.4,zorder=1)
 for n in children(tree,'segment'):
  if child(n,'layer')[1]!='F.Cu':continue
  x,y=map(float,child(n,'start')[1:3]);X,Y=map(float,child(n,'end')[1:3]);w=float(child(n,'width')[1])
  if max(x,X)<36.4 or min(x,X)>44.2 or max(y,Y)<8.1 or min(y,Y)>10.8:continue
  net=child(n,'net')[1];co=color.get(net,'#b5b9bb');length=math.hypot(X-x,Y-y)
  if length:
   dx=-(Y-y)*w/length/2;dy=(X-x)*w/length/2
   ax.add_patch(Polygon([(x+dx,y+dy),(X+dx,Y+dy),(X-dx,Y-dy),(x-dx,y-dy)],facecolor=co,edgecolor='none',zorder=2))
  for xx,yy in [(x,y),(X,Y)]:ax.add_patch(Circle((xx,yy),w/2,facecolor=co,edgecolor='none',zorder=2))
 seen=set()
 for p in copper['j1_smd_pads']:
  x,y,X,Y=p['bbox_kicad_xy_mm'];key=tuple([x,y,X,Y])
  if key in seen:continue
  seen.add(key);ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=color.get(p['net'],'#a4aaaf'),edgecolor='white',lw=.5,zorder=3))
 for f in asm['contact_overlap_actual_native_lands']:
  x,y,z,X,Y,Z=f['tail_bbox_mm'];ax.add_patch(Rectangle((x,-Y),X-x,Y-y,facecolor='#efba50',alpha=.55,edgecolor='#875b11',lw=.7,zorder=4))
 for n in children(tree,'via'):
  x,y=map(float,child(n,'at')[1:3]);d=float(child(n,'size')[1]);hole=float(child(n,'drill')[1]);net=child(n,'net')[1]
  if 36.4<x<44.2 and 8.1<y<10.8:
   ax.add_patch(Circle((x,y),d/2,facecolor=color.get(net,'#a4aaaf'),edgecolor='none',zorder=5));ax.add_patch(Circle((x,y),hole/2,color='white',zorder=6))
 ax.set(xlim=(36.5,44.1),ylim=(10.8,8.1),xlabel='Native KiCad X (mm)',ylabel='Native KiCad Y (mm)',aspect='equal')
 ax.set_title(f"{asm['name']}: edge gap {0 if asm['name']=='oem-row' else .2:.1f} mm | DRC errors {copper['drc_errors']} | minimum tail/land area overlap {asm['min_tail_overlap_area_fraction']:.1%}",fontsize=11)
 ax.grid(alpha=.12);ax.spines[['right','top']].set_visible(False)
fig.suptitle('Real routed PCB U-cut — solder-overlap tradeoff remains OPEN',fontsize=15)
fig.legend(handles=[Patch(facecolor=co,label=label) for co,label in [('#368567','GND copper'),('#c45a4a','VBUS copper'),('#3476ad','CC copper'),('#a4aaaf','Unconnected contact copper'),('#efba50','Nominal STEP contact tail')]],loc='outside lower center',ncol=5,fontsize=9,frameon=False)
for ext in ['png','svg']:fig.savefig(OUT/('native-usb-comparison.'+ext),dpi=170)
(OUT/'preview-render.json').write_text(json.dumps({'design_ready':False,'method':'Native PCB coordinates and STEP contact-face bounds; engineering top view, not fabricated joint',
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'native-assembly-check.json',OUT/'native-copper-check.json']}},indent=2)+'\n')
