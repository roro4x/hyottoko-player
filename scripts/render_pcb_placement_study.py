"""Plot actual imported courtyard bounds, not fabricated copper or a 3D model."""
from pathlib import Path
import json,hashlib,os,collections
os.environ.setdefault('MPLCONFIGDIR','/tmp/hyottoko-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Polygon
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/layout-study'
r=json.loads((OUT/'packing-report.json').read_text())
assert r['board_sha256']==hashlib.sha256((OUT/'hyottoko-xy-study.kicad_pcb').read_bytes()).hexdigest()
drc_path=OUT/'drc.json';board_path=OUT/'hyottoko-xy-study.kicad_pcb'
assert drc_path.stat().st_mtime>=board_path.stat().st_mtime,'Run native DRC after regenerating PCB'
drc=json.loads(drc_path.read_text());assert drc['source']==board_path.name
summary={'status':'NOT_READY','native_drc_violations':len(drc['violations']),
 'violation_types':dict(collections.Counter(v['type'] for v in drc['violations'])),
 'unconnected_items':len(drc['unconnected_items']),'ignored_checks':drc.get('ignored_checks',[]),
 'interpretation':'Counts describe the current routed copper study; no production acceptance. Default 0.5mm copper-to-edge criterion retained. No project-specific suppression added; KiCad default ignored checks listed explicitly.',
 'sources':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
 [Path(__file__),board_path,drc_path,OUT/'fp-lib-table']}}
(OUT/'drc-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
fig,ax=plt.subplots(figsize=(12,8),layout='constrained')
ax.add_patch(Rectangle((0,0),86,54.7,fill=False,lw=2,edgecolor='#263c50'))
ax.add_patch(Polygon(r['outline_mm'],facecolor='#eaf1e7',edgecolor='#38673c',lw=1.5))
x,y,X,Y=r['battery_reservation_xy_mm']
ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef0f2',edgecolor='#5a6873',ls='--'))
ax.text((x+X)/2,(y+Y)/2,'Резерв батареи\n36,8 × 52,3 мм\n\nБатарея ещё не выбрана\nТолщина / крепление / NTC\nне подтверждены',ha='center',va='center',fontsize=11,color='#354653')
x,y,X,Y=r['antenna_expanded_xy_reservation_mm']
ax.add_patch(Rectangle((max(0,x),max(0,y)),X-max(0,x),Y-max(0,y),facecolor='#fbefbd',edgecolor='#b8871b',ls='--',alpha=.7))
for ref,data in r['layout'].items():
 x,y,X,Y=data['bbox_mm']
 color='#88b6d3' if ref.startswith('U') else '#b7c9a0' if ref.startswith(('R','C')) else '#d7b8a1'
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=color,edgecolor='#304235',lw=.5))
 ax.text((x+X)/2,(y+Y)/2,ref+(' B' if data.get('side')=='B.Cu' else ''),ha='center',va='center',fontsize=5.5 if ref.startswith(('R','C')) else 7)
card_check=json.loads((OUT/'sd-card-access-check.json').read_text())
assert card_check['source_sha256']['hardware/layout-study/hyottoko-xy-study.kicad_pcb']==hashlib.sha256(board_path.read_bytes()).hexdigest()
x,y,X,Y=card_check['inserted_card_reserved_bbox_xy_mm']
ax.add_patch(Rectangle((x,y),X-x,Y-y,fill=False,edgecolor='#175d9b',lw=1.2,ls='--',zorder=6,label='microSD: справочный размер вставленной карты + резерв'))
ax.legend(loc='upper right',fontsize=7)
ax.text(23,2,'Антенная зона',fontsize=8,color='#6b500f')
ax.text(25,12,'RF-резерв XY\nИсключения: модуль\nи RC/SPI/развязка за feed',ha='center',fontsize=8,color='#6b500f')
ax.set(xlim=(-1,87),ylim=(56,-1),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('Rev C: размещение и соединённая медь — исследование\nОбщий вид courtyard, медь не показана. Не готово к изготовлению.',pad=14)
ax.set_xticks(range(0,87,10));ax.set_yticks(range(0,55,5));ax.grid(alpha=.12)
fig.savefig(OUT/'placement-preview.png',dpi=180);fig.savefig(OUT/'placement-preview.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(10,8),layout='constrained')
for ref in ['U3','L1','C4','C19','C6','C7','C5','R7','R6']:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#e8edf0',edgecolor='#7b8e9b',lw=.8,alpha=.7))
 ax.text((x+X)/2,(y+Y)/2,ref,ha='center',va='center',fontsize=10,zorder=5)
colors={'CHARGE_N':'#a43d75','USB_PGOOD_N':'#286da9','CC1':'#a63386','CC2':'#2570b5','BAT_ADC':'#c42570','BAT_SENSE_EN':'#216ca5','SENSE_GATE':'#8451a4','VBAT_SENSE_SW':'#b06b17','VSYS':'#b56b13','SW_L1':'#aa374f','SW_L2':'#a84fa8','+3V3':'#ca282b','GND':'#27784c','REG_VINA':'#3579ab',
 'VBUS':'#706920','VBAT_PROTECTED':'#175d9b','CHG_ISET':'#723e85',
 'REG_EN':'#286ca4','REG_EN_ON':'#8b47a3','CHG_ILIM':'#bc4e32','USB_ILIM_MODE':'#b57c11','CHG_TS_BIAS':'#36815d',
 'TEMP_REF':'#2c5a9b','GUARD_NTC':'#c17f18','TEMP_HOT':'#c93c3c','TEMP_COLD':'#16867e',
 'TEMP_WINDOW_OK':'#7c4f9d','TEMP_READY':'#85623b','TEMP_READY_FAST':'#b94385','CHG_DISABLE':'#222222','ESP_EN':'#8e44ad','ESP_BOOT_N':'#286ca4','UART_RX':'#c17f18','UART_TX':'#16867e','SD_SCK_MCU':'#996633','SD_MOSI_MCU':'#803b66',
 'SD_SCK':'#b66117','SD_MOSI':'#c43b77','SD_MISO':'#226cb4','SD_CS':'#6a4ea1',
 'SD_DAT1':'#358857','SD_DAT2':'#7a8533','SD_DETECT_N':'#318f9e','LED_STATUS':'#bc6633','LED_ANODE':'#b33458','KEY_PREV_N':'#366ca8','KEY_NEXT_N':'#39875c','KEY_PLAY_N':'#9355a5','KEY_VOL_DOWN_N':'#b46a24','KEY_VOL_UP_N':'#258c91'}
sd_nets={'SD_SCK_MCU','SD_MOSI_MCU','SD_SCK','SD_MOSI','SD_MISO','SD_CS','SD_DAT1','SD_DAT2','SD_DETECT_N'}
button_nets={'KEY_PREV_N','KEY_NEXT_N','KEY_PLAY_N','KEY_VOL_DOWN_N','KEY_VOL_UP_N'}
led_nets={'LED_STATUS','LED_ANODE'}
service_nets={'ESP_EN','ESP_BOOT_N','UART_RX','UART_TX'}
control_nets={'REG_EN','REG_EN_ON','CHG_ILIM','USB_ILIM_MODE','CHG_TS_BIAS'}
guard_nets={'TEMP_REF','GUARD_NTC','TEMP_HOT','TEMP_COLD','TEMP_WINDOW_OK','TEMP_READY','TEMP_READY_FAST','CHG_DISABLE'}
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm']
 if max(a[0],b[0])<17.6 or min(a[0],b[0])>34.5 or max(a[1],b[1])<21.5 or min(a[1],b[1])>34.4:continue
 label=t['net'] if t['net'] not in seen else None;seen.add(t['net'])
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[t['net']],lw=t['width_mm']*7,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),solid_capstyle='round',label=label,zorder=3)
for via in r['power_routing']['vias']:
 x,y=via['position_mm']
 if not(17.6<=x<=34.5 and 21.5<=y<=34.4):continue
 ax.add_patch(plt.Circle((x,y),via['pad_mm']/2,facecolor=colors[via['net']],edgecolor='black',lw=.5,zorder=4))
 ax.add_patch(plt.Circle((x,y),via['drill_mm']/2,facecolor='white',edgecolor='none',zorder=4))
ax.set(xlim=(17.6,34.5),ylim=(34.4,21.5),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('TPS63031: дорожки и переходные отверстия\nПунктир — In2.Cu; точки — B.Cu; GND-плоскость In1 не показана')
ax.legend(loc='upper left',ncol=3,fontsize=8);ax.grid(alpha=.12)
fig.savefig(OUT/'power-copper-preview.png',dpi=180);fig.savefig(OUT/'power-copper-preview.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(10,10),layout='constrained')
for ref in ['J1','U2','C1','C2','C20','C3','R3','R4','R5','R31','R6','R30','SW1','J2','U3','L1','C4','C19','C6','C7','U1','C8','C9']:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef1f3',edgecolor='#9aa7af',lw=.6,alpha=.6))
 ax.text((x+X)/2,(y+Y)/2,ref,ha='center',va='center',fontsize=8,zorder=5)
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net']
 if name in control_nets|guard_nets|service_nets|sd_nets|led_nets|button_nets:continue
 label=name if name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name],lw=t['width_mm']*4,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3)
for via in r['power_routing']['vias']:
 if via['net'] in control_nets|guard_nets|service_nets|sd_nets|led_nets|button_nets:continue
 x,y=via['position_mm'];ax.add_patch(plt.Circle((x,y),via['pad_mm']/2,facecolor=colors[via['net']],edgecolor='black',lw=.4,zorder=4))
ax.set(xlim=(0,48),ylim=(54.7,0),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('Путь питания USB / батарея → BQ24074 → TPS63031 → ESP32\nF.Cu — линия; In2.Cu — штрих; B.Cu — точки. Остальная PCB не закончена.')
ax.legend(loc='lower left',ncol=3,fontsize=8);ax.grid(alpha=.12)
fig.savefig(OUT/'main-power-path-preview.png',dpi=180);fig.savefig(OUT/'main-power-path-preview.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(10,10),layout='constrained')
for ref in ['U2','U3','R3','R4','R5','R6','R30','R31','SW1','C1','C2','C20','C3','C5','R7']:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef1f3',edgecolor='#9aa7af',lw=.6,alpha=.6))
 ax.text((x+X)/2,(y+Y)/2,ref,ha='center',va='center',fontsize=8,zorder=5)
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name in control_nets
 label=name if active and name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name] if active else '#b4b9bc',
  lw=1.4 if active else .5,alpha=1 if active else .45,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3 if active else 1)
for via in r['power_routing']['vias']:
 if via['net'] not in control_nets:continue
 x,y=via['position_mm'];ax.add_patch(plt.Circle((x,y),via['pad_mm']/2,facecolor=colors[via['net']],edgecolor='black',lw=.4,zorder=4))
ax.set(xlim=(18,48),ylim=(36,8),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('Управление питанием и настройки зарядника — частичная PCB\nF.Cu — линия; In2.Cu — штрих; B.Cu — точки. Термоконтроль показан отдельно.')
ax.legend(loc='lower right',fontsize=8);ax.grid(alpha=.12)
fig.savefig(OUT/'power-control-preview.png',dpi=180);fig.savefig(OUT/'power-control-preview.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(11,10),layout='constrained')
for ref in ['U901','U902','U903','U904','D901','J902']+[f'R90{i}' for i in range(1,10)]+[f'C90{i}' for i in range(1,6)]:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef1f3',edgecolor='#9aa7af',lw=.6,alpha=.6))
 ax.text((x+X)/2,(y+Y)/2,ref,ha='center',va='center',fontsize=8,zorder=5)
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name in guard_nets
 label=name if active and name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name] if active else '#aeb7be',
  lw=1.3 if active else .5,alpha=1 if active else .45,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3 if active else 1)
for via in r['power_routing']['vias']:
 if via['net'] not in guard_nets:continue
 x,y=via['position_mm'];ax.add_patch(plt.Circle((x,y),via['pad_mm']/2,facecolor=colors[via['net']],edgecolor='black',lw=.3,zorder=4))
ax.set(xlim=(27,48),ylim=(47,23.5),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('Температурный контроль и выход CE — разводка PCB\nF.Cu — линия; In2.Cu — штрих; B.Cu — точки. Динамика/тепловая связь не подтверждены.')
ax.legend(loc='upper left',ncol=2,fontsize=7);ax.grid(alpha=.12)
fig.savefig(OUT/'temperature-guard-preview.png',dpi=180);fig.savefig(OUT/'temperature-guard-preview.svg');plt.close(fig)
print('Placement and routed copper previews saved; full prototype is not qualified')

# Ground detail uses actual reloaded physical pad positions/sizes, including
# all nine split EPAD lands, rather than a guessed module body rectangle.
copper=json.loads((OUT/'power-copper-check.json').read_text())
assert copper['source_sha256']['hardware/layout-study/hyottoko-xy-study.kicad_pcb']==r['board_sha256']
fig,ax=plt.subplots(figsize=(10,10),layout='constrained')
ax.add_patch(Rectangle((5.6,1.4),13.2,5.4,facecolor='#fbefbd',edgecolor='#b8871b',ls='--',alpha=.6))
ax.text(12.2,6.25,'Номинальная антенная область',ha='center',fontsize=9,color='#6b500f')
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net']
 if max(a[0],b[0])<5 or min(a[0],b[0])>20 or max(a[1],b[1])<6.5 or min(a[1],b[1])>20.5:continue
 ax.plot([a[0],b[0]],[a[1],b[1]],color='#27784c' if name=='GND' else '#b7b7b7',
  alpha=1 if name=='GND' else .4,lw=t['width_mm']*6,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),solid_capstyle='round',zorder=2)
for p in copper['module_physical_ground_pads']:
 x,y=p['xy_mm'];bx,by,bX,bY=p['bbox_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor='#c4e0ce',edgecolor='#27784c',lw=.8,zorder=3))
 ax.text(x,y,p['number'],ha='center',va='center',fontsize=6,zorder=4)
for v in r['power_routing']['vias']:
 x,y=v['position_mm']
 if v['net']!='GND' or not(5<=x<=20 and 6.5<=y<=20.5):continue
 ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor='#27784c',edgecolor='black',lw=.5,zorder=5))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=6))
ax.set(xlim=(5.2,20),ylim=(20.6,6),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('ESP32: 29 физических площадок земли, включая 9 EPAD\nGND на F.Cu и vias к In1; площадки — bounding boxes\nПлоскость и точный контур custom-площадки не показаны')
ax.grid(alpha=.12)
fig.savefig(OUT/'module-ground-preview.png',dpi=180);fig.savefig(OUT/'module-ground-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(10,10),layout='constrained')
for ref in ['U1','C10','R8','R9','J3']:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef1f3',edgecolor='#9aa7af',lw=.6,alpha=.5))
 if ref=='U1':ax.text(12.2,9.,'U1 ESP32',ha='center',fontsize=10)
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name in service_nets
 if max(a[0],b[0])<1 or min(a[0],b[0])>22 or max(a[1],b[1])<7 or min(a[1],b[1])>28:continue
 label=name if active and name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name] if active else '#bbbbbb',
  alpha=1 if active else .2,lw=t['width_mm']*6 if active else 1.,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3 if active else 1)
for p in copper['esp_service_pads']:
 x,y=p['xy_mm'];bx,by,bX,bY=p['bbox_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',lw=.5,alpha=.6,zorder=4))
 label=p['ref']+'.'+p['number']
 if p['ref']=='J3':ax.text(x,24.05,label,ha='center',va='bottom',fontsize=7,zorder=6)
 else:ax.text(x,y-.5,label,ha='center',va='bottom',fontsize=7,zorder=6)
for v in r['power_routing']['vias']:
 x,y=v['position_mm']
 if v['net'] not in service_nets:continue
 ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.5,zorder=5))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=6))
ax.set(xlim=(1,22),ylim=(28,7),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('ESP32: EN, BOOT и UART до сервисных площадок J3\nF.Cu — линия; In2.Cu — штрих; B.Cu — точки. Динамика пуска не проверена')
ax.legend(loc='upper right',fontsize=8);ax.grid(alpha=.12)
fig.savefig(OUT/'esp-service-preview.png',dpi=180);fig.savefig(OUT/'esp-service-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(12,12),layout='constrained')
for ref in ['J5','R12','R13','R14','R15','R16','R17','R18','C11','C12']:
 x,y,X,Y=r['layout'][ref]['bbox_mm']
 ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor='#eef1f3',edgecolor='#9aa7af',lw=.6,alpha=.5))
 if ref!='J5':ax.text((x+X)/2,y-.3,ref,ha='center',fontsize=8)
for poly in copper['sd_footprint_top_keepouts_xy_mm']:
 ax.add_patch(Polygon(poly,facecolor='#f7d6bf',edgecolor='#b67749',hatch='///',alpha=.5,zorder=2))
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name in sd_nets
 if max(a[0],b[0])<1 or min(a[0],b[0])>35 or max(a[1],b[1])<12 or min(a[1],b[1])>47:continue
 label=name if active and name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name] if active else '#999999',
  alpha=1 if active else .2,lw=t['width_mm']*6 if active else 1.,
  ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3 if active else 1)
for p in copper['sd_physical_pads']:
 x,y=p['xy_mm'];bx,by,bX,bY=p['bbox_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',lw=.4,alpha=.6,zorder=4))
 if p['ref']=='J5':ax.text(x,y-.4,p['number'],ha='center',fontsize=6,zorder=6)
for v in r['power_routing']['vias']:
 if v['net'] not in sd_nets:continue
 x,y=v['position_mm']
 ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.4,zorder=5))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=6))
ax.set(xlim=(1,35),ylim=(47,12),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('microSD: SPI, детектирование и подтяжки\nШтриховка — штатные запреты F.Cu footprint. Связность проверена, SI/динамика — нет')
ax.legend(loc='upper right',ncol=2,fontsize=7);ax.grid(alpha=.12)
fig.savefig(OUT/'sd-copper-preview.png',dpi=180);fig.savefig(OUT/'sd-copper-preview.svg');plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(13,8),layout='constrained',gridspec_kw={'width_ratios':[1,1.4]})
for ax in axes:
 for t in r['power_routing']['track_segments']:
  a,b=t['start_mm'],t['end_mm'];net=t['net'];active=net in led_nets or (net=='GND' and min(a[1],b[1])>49.)
  ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[net] if active else '#aaaaaa',alpha=1 if active else .15,
   lw=t['width_mm']*6 if active else .8,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),zorder=3 if active else 1)
 for v in r['power_routing']['vias']:
  if v['net'] not in led_nets and not(v['net']=='GND' and v['position_mm'][1]>45):continue
  x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.5,zorder=4))
  ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=5))
 for p in copper['ui_physical_pads']:
  bx,by,bX,bY=p['bbox_mm'];x,y=p['xy_mm']
  ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',alpha=.5,zorder=4))
  ax.text(x,y-.4,p['ref']+'.'+p['number'],ha='center',fontsize=6,zorder=6,clip_on=True)
 ax.grid(alpha=.12);ax.set_xlabel('X, мм');ax.set_ylabel('Y, мм')
axes[0].set(xlim=(17,30),ylim=(47,13),aspect='equal');axes[0].set_title('LED: GPIO → R24 → D1 → GND')
axes[1].set(xlim=(1,44),ylim=(53,46.5),aspect='equal');axes[1].set_title('Земли пяти кнопок\nПоказаны земли; сигналы всех пяти кнопок — отдельно',fontsize=10)
fig.suptitle('LED и земли кнопок — частичная PCB\nЯркость и работа кнопок не проверены',fontsize=12)
fig.savefig(OUT/'ui-copper-preview.png',dpi=180);fig.savefig(OUT/'ui-copper-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(10,12),layout='constrained')
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name=='KEY_PREV_N'
 ax.plot([a[0],b[0]],[a[1],b[1]],color='#366ca8' if active else '#999999',alpha=1 if active else .15,
  lw=t['width_mm']*6 if active else .8,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),zorder=3 if active else 1)
for v in r['power_routing']['vias']:
 if v['net']!='KEY_PREV_N':continue
 x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor='#366ca8',edgecolor='black',lw=.5,zorder=4))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=5))
for p in copper['button_prev_and_filter_pads']:
 bx,by,bX,bY=p['bbox_mm'];x,y=p['xy_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',alpha=.5,zorder=4))
 ax.text(x,y-.4,p['ref']+'.'+p['number'],ha='center',fontsize=7,zorder=6,clip_on=True)
ax.set(xlim=(1,30.5),ylim=(52,15),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('PREV: SW3 + R19/C13 → GPIO25\nЛиния — F.Cu; штрих — In2.Cu; точки — B.Cu. Другие входы показаны отдельно')
ax.grid(alpha=.12)
fig.savefig(OUT/'button-prev-preview.png',dpi=180);fig.savefig(OUT/'button-prev-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(12,10),layout='constrained')
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name=='KEY_NEXT_N'
 ax.plot([a[0],b[0]],[a[1],b[1]],color='#39875c' if active else '#999999',alpha=1 if active else .15,
  lw=t['width_mm']*6 if active else .8,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),zorder=3 if active else 1)
for v in r['power_routing']['vias']:
 if v['net']!='KEY_NEXT_N':continue
 x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor='#39875c',edgecolor='black',lw=.5,zorder=4))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=5))
for p in copper['button_next_pads']:
 bx,by,bX,bY=p['bbox_mm'];x,y=p['xy_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',alpha=.5,zorder=4))
 ax.text(x,y-.4,p['ref']+'.'+p['number'],ha='center',fontsize=7,zorder=6,clip_on=True)
ax.set(xlim=(4,46.8),ylim=(52,18),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('NEXT: SW4 + R20/C14 → GPIO26\nЛиния — F.Cu; штрих — In2.Cu; точки — B.Cu. Другие входы показаны отдельно')
ax.grid(alpha=.12)
fig.savefig(OUT/'button-next-preview.png',dpi=180);fig.savefig(OUT/'button-next-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(12,10),layout='constrained')
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name=='KEY_PLAY_N'
 ax.plot([a[0],b[0]],[a[1],b[1]],color='#9355a5' if active else '#999999',alpha=1 if active else .15,
  lw=t['width_mm']*6 if active else .8,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),zorder=3 if active else 1)
for v in r['power_routing']['vias']:
 if v['net']!='KEY_PLAY_N':continue
 x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor='#9355a5',edgecolor='black',lw=.5,zorder=4))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=5))
for p in copper['button_play_pads']:
 bx,by,bX,bY=p['bbox_mm'];x,y=p['xy_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',alpha=.5,zorder=4))
 ax.text(x,y-.4,p['ref']+'.'+p['number'],ha='center',fontsize=7,zorder=6,clip_on=True)
ax.set(xlim=(6,48.),ylim=(52,16),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('PLAY: SW5 + R21/C15 → GPIO27\nЛиния — F.Cu; штрих — In2.Cu; точки — B.Cu. VOL± показаны отдельно')
ax.grid(alpha=.12)
fig.savefig(OUT/'button-play-preview.png',dpi=180);fig.savefig(OUT/'button-play-preview.svg');plt.close(fig)

fig,ax=plt.subplots(figsize=(12,12),layout='constrained')
vol_nets={'KEY_VOL_DOWN_N','KEY_VOL_UP_N'}
seen=set()
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];name=t['net'];active=name in vol_nets
 label=name if active and name not in seen else None;seen.add(name)
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[name] if active else '#999999',alpha=1 if active else .15,
  lw=t['width_mm']*6 if active else .8,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),label=label,zorder=3 if active else 1)
for v in r['power_routing']['vias']:
 if v['net'] not in vol_nets:continue
 x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.5,zorder=4))
 ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',edgecolor='none',zorder=5))
for p in copper['button_volume_pads']:
 bx,by,bX,bY=p['bbox_mm'];x,y=p['xy_mm']
 ax.add_patch(Rectangle((bx,by),bX-bx,bY-by,facecolor=colors[p['net']],edgecolor='#333333',alpha=.5,zorder=4))
 ax.text(x,y-.4,p['ref']+'.'+p['number'],ha='center',fontsize=6,zorder=6,clip_on=True)
ax.set(xlim=(1.2,48),ylim=(53.5,15),xlabel='X, мм',ylabel='Y, мм',aspect='equal')
ax.set_title('VOL− / VOL+: SW6/R22/C16 → GPIO32, SW7/R23/C17 → GPIO33\nЛиния — F.Cu; штрих — In2.Cu; точки — B.Cu. Проверена медь, не работа устройства')
ax.legend(loc='upper right',fontsize=8);ax.grid(alpha=.12)
fig.savefig(OUT/'button-volume-preview.png',dpi=180);fig.savefig(OUT/'button-volume-preview.svg');plt.close(fig)

# Battery network: actual saved pad boxes and generated copper, no analog model.
battery_nets={'BAT_ADC','BAT_SENSE_EN','SENSE_GATE','VBAT_SENSE_SW','VBAT_PROTECTED'}
fig,axes=plt.subplots(1,2,figsize=(13,8))
for ax,lim in zip(axes,[(1,43,8,45),(1.5,8.5,12,26)]):
 for t in r['power_routing']['track_segments']:
  a,b=t['start_mm'],t['end_mm'];active=t['net'] in battery_nets
  ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[t['net']] if active else '#bbbbbb',alpha=1 if active else .16,lw=t['width_mm']*5,linestyle={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'),zorder=3 if active else 1)
 for p in copper['battery_sense_pads']:
  x,y,X,Y=p['bbox_mm'];ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=colors[p['net']],alpha=.6,zorder=4));ax.text(X+.1,y,p['ref']+'.'+p['number'],fontsize=6,clip_on=True)
 for v in r['power_routing']['vias']:
  if v['net'] in battery_nets:
   x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.4,zorder=4))
 ax.set_xlim(lim[0],lim[1]);ax.set_ylim(lim[3],lim[2]);ax.set_aspect('equal');ax.grid(alpha=.2);ax.set_xlabel('mm');ax.set_ylabel('mm')
axes[0].set_title('Battery switch and control routes');axes[1].set_title('ADC divider and local C18')
fig.suptitle('18 contacts connected; solid F.Cu / dashed In2.Cu / dotted B.Cu; analog behavior unqualified')
fig.tight_layout()
for ext in ['png','svg']:fig.savefig(OUT/('battery-sense-preview.'+ext),dpi=160)
plt.close(fig)

# USB CC view uses native saved contacts and actual generated copper.
fig,ax=plt.subplots(figsize=(9,9))
for t in r['power_routing']['track_segments']:
 a,b=t['start_mm'],t['end_mm'];active=t['net'] in {'CC1','CC2'}
 ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[t['net']] if active else '#aaaaaa',alpha=1 if active else .2,lw=t['width_mm']*7 if active else 1,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'))
for p in copper['usb_cc_pads']:
 x,y,X,Y=p['bbox_mm'];ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=colors[p['net']],alpha=.6,zorder=4));ax.text(X+.1,y,p['ref']+'.'+p['number'],fontsize=8,clip_on=True)
for v in r['power_routing']['vias']:
 if v['net'] in {'CC1','CC2'}:
  x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.5,zorder=4));ax.add_patch(plt.Circle((x,y),v['drill_mm']/2,facecolor='white',zorder=5))
ax.set(xlim=(34,47),ylim=(23,8),aspect='equal',xlabel='X, mm',ylabel='Y, mm',title='USB-C CC1 / CC2: separate 5.1k resistors to GND\nSolid F.Cu / dashed In2.Cu / dotted B.Cu; six contacts checked\nConnector cutout and USB electrical behavior remain unqualified')
ax.grid(alpha=.2);fig.tight_layout()
for ext in ['png','svg']:fig.savefig(OUT/('usb-cc-preview.'+ext),dpi=160)
plt.close(fig)

# Remaining low-rate status inputs and bare backside test lands.
fig,axes=plt.subplots(1,2,figsize=(14,9))
for ax in axes:
 for t in r['power_routing']['track_segments']:
  a,b=t['start_mm'],t['end_mm'];active=t['net'] in {'CHARGE_N','USB_PGOOD_N'}
  ax.plot([a[0],b[0]],[a[1],b[1]],color=colors[t['net']] if active else '#bbbbbb',alpha=1 if active else .12,lw=t['width_mm']*5 if active else .7,ls={'In2.Cu':'--','B.Cu':':'}.get(t['layer'],'-'))
 for p in copper['remaining_signal_pads']:
  x,y,X,Y=p['bbox_mm'];ax.add_patch(Rectangle((x,y),X-x,Y-y,facecolor=colors[p['net']],alpha=.65,zorder=4));ax.text(X+.2,y,p['ref']+'.'+p['number'],fontsize=7,clip_on=True)
 for v in r['power_routing']['vias']:
  if v['net'] in {'CHARGE_N','USB_PGOOD_N'}:
   x,y=v['position_mm'];ax.add_patch(plt.Circle((x,y),v['pad_mm']/2,facecolor=colors[v['net']],edgecolor='black',lw=.3,zorder=4))
 ax.set_aspect('equal');ax.grid(alpha=.15);ax.set_xlabel('X, mm');ax.set_ylabel('Y, mm')
axes[0].set(xlim=(1,47),ylim=(46,7),title='CHARGE_N / USB_PGOOD_N: complete low-rate status routes')
axes[1].set(xlim=(18,46),ylim=(47,27),title='R25 (F.Cu); TP901 / TP902 / TP903 bare B.Cu lands')
fig.suptitle('All 300 named-net pads connected; solid F.Cu / dashed In2.Cu / dotted B.Cu\nPCB mechanics, RF and electrical behavior remain unqualified')
fig.tight_layout()
for ext in ['png','svg']:fig.savefig(OUT/('remaining-signals-preview.'+ext),dpi=160)
plt.close(fig)
