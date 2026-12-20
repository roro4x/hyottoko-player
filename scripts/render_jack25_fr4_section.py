"""Rasterize the generated native section's simple paths for review, no CAD edits."""
from pathlib import Path
import re, xml.etree.ElementTree as ET
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/jack25-fr4-retention'
tree=ET.parse(OUT/'native-section.svg')
fig=plt.figure(figsize=(11,4.3),dpi=180,facecolor='#faf9f6')
ax=fig.add_axes([0,0,1,1]); ax.set_xlim(0,1100); ax.set_ylim(430,0); ax.axis('off')
clip=Rectangle((35,100),1020,176,transform=ax.transData)
for node in tree.iter():
    tag=node.tag.split('}')[-1]
    if tag=='path':
        coords=[float(n) for n in re.findall(r'-?\d+(?:\.\d+)?',node.attrib['d'])]
        points=list(zip(coords[::2],coords[1::2]))
        p=Polygon(points,closed=node.attrib['d'].endswith('Z'),facecolor=node.attrib['fill'],
                  edgecolor='#263747',linewidth=.5,alpha=.8)
        p.set_clip_path(clip); ax.add_patch(p)
    elif tag=='text':
        ax.text(float(node.attrib['x']),float(node.attrib['y']),node.text,
                fontsize=float(node.attrib.get('font-size','17'))*.72,color='#263747',va='baseline')
fig.savefig(OUT/'native-section.png',dpi=180)
print(OUT/'native-section.png')
