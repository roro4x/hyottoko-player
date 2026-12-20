"""Draw the conditional body-only budget; this is not an enclosure CAD check."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/research/sources/akyga'
data = json.loads((OUT / 'battery-evidence.json').read_text())
fit = data['conditional_body_fit']
fig, (plan, section) = plt.subplots(1, 2, figsize=(12, 5.8), gridspec_kw={'width_ratios': [1, 1]})
fig.patch.set_facecolor('#f6f4ee')
for ax in (plan, section):
    ax.set_facecolor('#f6f4ee')
    ax.spines[['top', 'right']].set_visible(False)

plan.add_patch(Rectangle((0, 0), 86, 54.7, fill=False, lw=1.8, ec='#303b46'))
x0, y0, x1, y1 = fit['reservation_xy_mm']
plan.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, fill=False, ls='--', ec='#876838'))
bx, by, bz = fit['example_body_origin_mm']
dx, dy, dz = fit['max_body_xyz_mm']
plan.add_patch(Rectangle((bx, by), dx, dy, fc='#a8cbbd', ec='#285448', lw=1.5))
plan.text(66.4, 27.35, 'Тело батареи\n35 × 43,5 мм', ha='center', va='center', fontsize=11)
plan.text(23, 29, 'Область PCB\nна этой схеме\nне проверяется', ha='center', va='center', color='#68717b')
plan.set(xlim=(-2, 88), ylim=(57, -2), xlabel='X, мм', ylabel='Y, мм', title='Вид сверху: тело в резерве батареи')
plan.set_aspect('equal')

for z in (0, 4.5):
    section.add_patch(Rectangle((0, z), 35, .4, fc='#747d87'))
section.add_patch(Rectangle((0, .4), 35, .1, fc='#d9ac69'))
section.add_patch(Rectangle((0, .5), 35, 3.4, fc='#a8cbbd', ec='#285448'))
section.text(17.5, 2.2, 'Тело защищённой сборки\n3,4 мм при заданных\nусловиях измерения', ha='center', va='center', fontsize=10)
for a, b, label in [(0,4.9,'4,9 мм'),(.5,3.9,'3,4 мм'),(3.9,4.5,'0,6 мм')]:
    x = -3 if label=='4,9 мм' else 38
    section.annotate('', (x,b), (x,a), arrowprops={'arrowstyle':'<->', 'color':'#303b46'})
    section.text(x+(-1 if x<0 else 1), (a+b)/2, label, ha='right' if x<0 else 'left', va='center', fontsize=9)
section.text(17.5, -.55, 'Панели по 0,4 мм — допущение\nКрепление 0,1 мм — допущение', ha='center', va='top', fontsize=10)
section.set(xlim=(-11,51), ylim=(-1.8,5.5), yticks=[0,.5,3.9,4.5,4.9], ylabel='Z от низа корпуса, мм', title='Разрез: условный бюджет высоты')
section.set_xticks([])
fig.suptitle('AKY0822 / AKY2633 — условная посадка только тела сборки', fontsize=14, weight='bold', y=.97)
fig.text(.5,.045,'Не учтены: провода, разъём, NTC, допуски, расширение, стык и прочность корпуса.\n3,4 мм измерены при 300 gf и 25 ± 0,5 °C; свободный размер и изменение за срок службы не подтверждены.',ha='center',fontsize=10,color='#6b4939')
fig.subplots_adjust(top=.82,bottom=.23,wspace=.35)
fig.savefig(OUT / 'conditional-body-fit.png',dpi=180,facecolor=fig.get_facecolor())
fig.savefig(OUT / 'conditional-body-fit.svg',facecolor=fig.get_facecolor())
print(OUT / 'conditional-body-fit.png')
