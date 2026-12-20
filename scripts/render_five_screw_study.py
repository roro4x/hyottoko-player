"""Orthographic depth-buffer preview of tessellation read from saved FreeCAD."""
from pathlib import Path
import json,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.colors import to_rgb
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/five-screw-case-study'
source=OUT/'scene-mesh.json';scene=json.loads(source.read_text())
for o in scene:
 n=o['name'];o['triangles']=o['faces']
 o['category']=('shell' if n in ['LowerShell','UpperShell'] else 'pusher' if n.endswith('PrintedPusher') else 'pcb' if n=='DiagnosticPCB_WithNotch' else 'usb' if n=='NominalUSB4500' else 'battery' if n=='UnselectedBatteryVolume' else 'wire' if n.startswith('LeadRoutingReserve') else 'screw' if n.endswith('HorizontalScrew') else 'reserve')
colors={'shell':'#c3c8c9','pusher':'#bd7845','pcb':'#387b60','usb':'#989da2','battery':'#568bad','reserve':'#8ebca8','wire':'#dba63d','screw':'#555c62'}
categories=list(colors)
eye=np.array([-.50,.80,1.35]);eye/=np.linalg.norm(eye)
right=np.cross([0,0,1],eye);right/=np.linalg.norm(right)
up=np.cross(eye,right)
rotation=np.column_stack([right,up,eye])
light=np.array([-.3,.4,.85]);light/=np.linalg.norm(light)
def render(open_view):
    width,height=1200,820
    canvas=np.full((height,width,3),255,dtype=np.uint8)
    depth=np.full((height,width),-np.inf);ids=np.full((height,width),-1,dtype=np.int16)
    corners=np.array([[x,y,z] for x in [0,86] for y in [0,54.7] for z in [0,4.9]])@rotation
    lo=corners[:,:2].min(axis=0);hi=corners[:,:2].max(axis=0)
    scale=min((width-80)/(hi[0]-lo[0]),(height-80)/(hi[1]-lo[1]));centre=(lo+hi)/2
    triangles=0
    for o in scene:
        if open_view and (o['name']=='UpperShell' or o['category'] in ['pusher','screw']):continue
        vertices=np.array(o['vertices']);vertices[:,1]+=54.7
        proj=vertices@rotation
        proj[:,0]=(proj[:,0]-centre[0])*scale+width/2
        proj[:,1]=height/2-(proj[:,1]-centre[1])*scale
        rgb=np.array(to_rgb(colors[o['category']]))
        for tri_indices in o['triangles']:
            tri=proj[np.array(tri_indices)]
            x0,y0,z0=tri[0];x1,y1,z1=tri[1];x2,y2,z2=tri[2]
            den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
            if abs(den)<1e-10:continue
            xmin=max(0,int(np.floor(tri[:,0].min())));xmax=min(width-1,int(np.ceil(tri[:,0].max())))
            ymin=max(0,int(np.floor(tri[:,1].min())));ymax=min(height-1,int(np.ceil(tri[:,1].max())))
            if xmin>xmax or ymin>ymax:continue
            xx,yy=np.meshgrid(np.arange(xmin,xmax+1)+.5,np.arange(ymin,ymax+1)+.5)
            a=((y1-y2)*(xx-x2)+(x2-x1)*(yy-y2))/den
            b=((y2-y0)*(xx-x2)+(x0-x2)*(yy-y2))/den;c=1-a-b
            zz=a*z0+b*z1+c*z2
            current=depth[ymin:ymax+1,xmin:xmax+1]
            hit=(a>=-1e-9)&(b>=-1e-9)&(c>=-1e-9)&(zz>current)
            if not hit.any():continue
            xyz=vertices[np.array(tri_indices)];normal=np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0])
            normal/=max(np.linalg.norm(normal),1e-12)
            shade=.55+.45*abs(normal@light)
            canvas[ymin:ymax+1,xmin:xmax+1][hit]=np.round(rgb*shade*255).astype(np.uint8)
            current[hit]=zz[hit];ids[ymin:ymax+1,xmin:xmax+1][hit]=categories.index(o['category'])
            triangles+=1
    visible={k:int(np.count_nonzero(ids==i)) for i,k in enumerate(categories)}
    assert visible['battery']>1000 if open_view else visible['battery']==0
    if not open_view:assert visible['pusher']>100
    return canvas,{'open_view':open_view,'rasterized_triangles':triangles,'visible_pixels':visible}

fig,axes=plt.subplots(1,2,figsize=(14,7.8),layout='constrained')
reports=[]
for ax,open_view in zip(axes,[True,False]):
    canvas,report=render(open_view);reports.append(report)
    ax.imshow(canvas);ax.axis('off')
    ax.set_title('Upper half removed - component envelopes' if open_view else 'Assembled draft -86 x54.7 x4.9 mm',fontsize=12)
fig.suptitle('Five side screws + AKY0300 candidate - NOT PRINT-READY',fontsize=17)
fig.legend(handles=[Patch(facecolor=colors[k],label=t) for k,t in [('shell','Printed shell draft'),('pusher','Captive pusher placeholders'),
           ('pcb','Diagnostic PCB notch'),('usb','Nominal USB CAD'),('battery','AKY0300 body under 300gf'),('wire','Unqualified lead routing reserves'),('screw','Simplified M1.2 screws'),('reserve','Courtyard / height reserves')]],
           loc='lower center',ncol=3,fontsize=10,bbox_to_anchor=(.5,.04),frameon=False)
fig.supxlabel('Native PCB unchanged. Battery free-state size, wire transition, threads and PETG tolerances pending.',fontsize=11,y=.015)
for ext in ['png','svg']:fig.savefig(OUT/f'five-screw-preview.{ext}',dpi=160)
(OUT/'preview-render.json').write_text(json.dumps({'method':'orthographic triangle depth buffer; saved FreeCAD tessellation',
       'design_ready':False,'views':reports,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                                        for p in [Path(__file__),source]}},indent=2)+'\n')
