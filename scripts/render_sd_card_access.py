"""Draw conditional native-checked card/reference-wall coupon; no exact CAD."""
from pathlib import Path
import json,os,hashlib
os.environ.setdefault('MPLCONFIGDIR','/tmp/hyottoko-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'mechanical/sd-card-access-study'
r=json.loads((OUT/'access-coupon-check.json').read_text())
for name,want in r['source_sha256'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==want,name
card=r['card_access_envelope_bbox_xyz_mm'];sweep=r['withdrawal_sweep_bbox_xyz_mm'];port=r['draft_port_cut_bbox_xyz_mm']
fig,axes=plt.subplots(2,1,figsize=(11,7),layout='constrained')
ax=axes[0]
ax.axvline(0,color='#263c50',lw=2,label='Внешний край карточки')
ax.add_patch(Rectangle((sweep[0],card[1]),sweep[3]-sweep[0],card[4]-card[1],fill=False,ls='--',edgecolor='#999999'))
ax.add_patch(Rectangle((card[0],card[1]),card[3]-card[0],card[4]-card[1],facecolor='#91bddd',edgecolor='#175d9b',alpha=.8))
ax.text((card[0]+card[3])/2,(card[1]+card[4])/2,'Резерв вставленной карты\nсправочный размер + 0,2 мм/сторону',ha='center',va='center',fontsize=9)
ax.annotate('Извлечение: сценарий 20 мм',xy=(card[0]-20,28),xytext=(card[0],28),ha='right',arrowprops={'arrowstyle':'->'},fontsize=9)
ax.set(xlim=(-21,20),ylim=(43,26),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('Вид сверху: вставленная карта внутри габарита; путь извлечения направлен наружу')
ax.grid(alpha=.15)
ax=axes[1]
for z in [0,4.5]:ax.add_patch(Rectangle((0,z),23,.4,facecolor='#bbbbbb',edgecolor='#555555'))
for z,Z in [(.4,port[2]),(port[5],4.5)]:ax.add_patch(Rectangle((0,z),.4,Z-z,facecolor='#bbbbbb',edgecolor='#555555'))
ax.add_patch(Rectangle((card[0],card[2]),card[3]-card[0],card[5]-card[2],facecolor='#91bddd',edgecolor='#175d9b',alpha=.8))
ax.axvline(0,color='#263c50',lw=1)
ax.text(10,2.4,'Объём доступа по полной высоте слота;\nне точная форма и посадка карты',ha='center',va='center',fontsize=9)
ax.set(xlim=(-1,23),ylim=(-.3,5.2),xlabel='X, мм',ylabel='Z, мм',aspect='equal')
ax.set_title('Условное сечение: панели 0,4 мм и порт в одной боковой стенке')
ax.grid(alpha=.15)
fig.suptitle('Исследование доступа microSD — не полный корпус и не проверка печати',fontsize=14)
fig.savefig(OUT/'access-preview.png',dpi=180);fig.savefig(OUT/'access-preview.svg');plt.close(fig)
print('Conditional SD access previews saved')
