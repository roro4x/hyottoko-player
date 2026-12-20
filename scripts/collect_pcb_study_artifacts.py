"""Snapshot incomplete board evidence after checking current provenance links."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/layout-study'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
board=OUT/'hyottoko-xy-study.kicad_pcb';packing=json.loads((OUT/'packing-report.json').read_text())
assert packing['board_sha256']==sha(board)
for name,want in packing['source_sha256'].items():
 p=Path(name) if Path(name).is_absolute() else ROOT/name
 assert sha(p)==want,name
for name,key in [('power-copper-check.json','source_sha256'),('drc-summary.json','sources')]:
 r=json.loads((OUT/name).read_text())
 for p,want in r[key].items():assert sha(ROOT/p)==want,(name,p)
guard=json.loads((OUT/'power-copper-check.json').read_text())
assert guard['all_named_copper_connected'] is True
assert guard['remaining_signal_physical_pads_checked']==13
assert guard['remaining_unconnected_items']==0
assert all(g['status']=='PASS' for g in guard['complete_net_checks'].values())
assert guard['usb_cc_physical_pads_checked']==6
assert len(guard['usb_cc_pads'])==6
assert guard['battery_sense_physical_pads_checked']==18
assert len(guard['battery_sense_pads'])==18
assert guard['temperature_guard_active_pins_checked']==51
assert len(guard['temperature_guard_references'])==20
assert guard['module_physical_ground_pads_checked']==29
assert guard['module_epad_physical_lands_checked']==9
assert guard['esp_service_j3_pins_checked']==6
assert guard['esp_service_active_pins_checked']==16
assert guard['sd_physical_active_pads_checked']==39
assert guard['sd_j5_physical_pads_checked']==14
assert guard['sd_clock_firmware_khz']==10000
assert guard['led_active_pads_checked']==5
assert guard['button_ground_physical_pads_checked']==10
assert len(guard['ui_physical_pads'])==15
assert guard['button_channels_completed']==['PREV','NEXT','PLAY','VOL_DOWN','VOL_UP']
assert guard['button_signal_routes_complete'] is True
assert guard['all_button_physical_active_pads_checked']==45
assert len(guard['button_volume_pads'])==18
assert guard['button_play_physical_active_pads_checked']==9
assert len(guard['button_play_pads'])==9
assert guard['button_next_physical_active_pads_checked']==9
assert len(guard['button_next_pads'])==9
assert guard['button_prev_physical_active_pads_checked']==9
assert guard['button_filter_ground_pads_checked']==5
assert len(guard['button_prev_and_filter_pads'])==13
assert all(g['status']=='PASS' for g in guard['local_groups'].values())
files=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json']
files+=[ROOT/'scripts'/s for s in ['build_pcb_placement_study.py','pcb_power_layout.py',
 'check_pcb_power_layout.py','render_pcb_placement_study.py','collect_pcb_study_artifacts.py','pcb_stackup.py',
 'pcb_power_control.py','pcb_temperature_guard.py','pcb_module_ground.py','pcb_esp_service.py','pcb_sd_routes.py','pcb_ui_routes.py','pcb_button_next.py','pcb_button_play.py','pcb_button_volume.py','pcb_battery_sense.py','pcb_usb_cc.py','pcb_remaining_signals.py','check_complete_copper_negative.py','check_via_paste_clearance.py']]
files += [ROOT/'hardware/stackup-study/stackup.json',ROOT/'docs/research/sources/jlcpcb-0p8-stackup-ax.txt']
files += [ROOT/'docs/research/sources/battery-candidates-layout.json',ROOT/'docs/datasheets/robiton-lp304560-chipdip.pdf']
files += [ROOT/p for p in ['scripts/status_led.py','scripts/check_status_led.py',
 'docs/research/sources/status-led.json','docs/research/sources/chipdip-kp1608surc.txt',
 'docs/datasheets/kingbright-kp-1608surc-v19a.pdf','docs/datasheets/kingbright-kp-1608surc-offer.pdf',
 'hardware/rev-c/libraries/Hyottoko.pretty/LED_Kingbright_KP1608SURC.kicad_mod',
 'hardware/rev-c/reports/status-led-check.json']]
files += [ROOT/p for p in ['scripts/battery_connection.py','scripts/check_battery_connection.py',
 'docs/research/battery-connection-2026-10-22.md','docs/research/sources/battery-connection/selection.json',
 'hardware/rev-c/battery-assembly-bom-draft.csv','hardware/rev-c/reports/battery-connection-check.json']]
battery_report=json.loads((ROOT/'hardware/rev-c/reports/battery-connection-check.json').read_text())
assert battery_report['status']=='JST_ACH_PAD_NET_AND_ASSEMBLY_BOM_PASS'
for name,want in battery_report['source_sha256'].items():
 p=ROOT/name;assert sha(p)==want,('battery connection',name);files.append(p)
for name in ['hardware/layout-study/complete-copper-negative-check.json','hardware/layout-study/sd-card-access-check.json',
 'hardware/layout-study/via-paste-check.json',
 'hardware/layout-study/power-trace-dc-estimate.json',
 'mechanical/sd-card-access-study/access-coupon-check.json',
 'hardware/reports/bluetooth-mechanical-budget.json']:
 p=ROOT/name;report=json.loads(p.read_text());files.append(p)
 if name.endswith('complete-copper-negative-check.json'):
  assert report['status']=='PHYSICAL_CONNECTIVITY_NEGATIVE_PROBES_PASS' and report['saved_board_unchanged'] and len(report['checks'])==3
 if name.endswith('via-paste-check.json'):
  assert report['status']=='VIA_CIRCLES_OUTSIDE_NATIVE_PAD_PASTE_BOUNDS'
  assert report['minimum_conservative_gap_mm']>=report['engineering_nominal_gap_target_mm']-1e-7
 for source_name,want in report['source_sha256'].items():
  q=Path(source_name) if Path(source_name).is_absolute() else ROOT/source_name
  assert sha(q)==want,(name,source_name)
  # Bundled native footprint is checked above but lies outside this project.
  if q.is_relative_to(ROOT):files.append(q)
 if 'step_sha256' in report:assert sha(ROOT/'mechanical/sd-card-access-study/sd-card-access.step')==report['step_sha256']
files += [ROOT/p for p in ['scripts/check_sd_card_access.py','scripts/render_sd_card_access.py',
 'mechanical/study_sd_card_access.py','mechanical/sd-card-access-study/sd-card-access.FCStd',
 'mechanical/sd-card-access-study/sd-card-access.step','mechanical/sd-card-access-study/access-preview.png',
 'mechanical/sd-card-access-study/access-preview.svg','mechanical/sd-card-access-study/README.md',
 'docs/research/controls-z-and-card-access-2026-10-22.md',
 'scripts/estimate_power_trace_resistance.py','docs/research/main-power-routing-2026-10-22.md',
 'docs/datasheets/bq24074.pdf','docs/research/power-control-routing-2026-10-22.md',
 'docs/research/temperature-guard-routing-2026-10-22.md',
 'docs/research/module-ground-routing-2026-10-22.md','docs/datasheets/esp32-mini-1.pdf',
 'docs/research/esp-service-routing-2026-10-22.md',
 'docs/research/sd-routing-2026-10-22.md','firmware/bluetooth/main/audio_source.c',
 'docs/research/ui-led-ground-routing-2026-10-22.md',
 'docs/research/remaining-signals-routing-2026-10-22.md','docs/research/usb-cc-routing-2026-10-22.md','scripts/check_usb_footprint.py','hardware/rev-c/reports/usb-landpattern-check.json','docs/datasheets/gct-usb4500-drawing.pdf','docs/research/battery-sense-routing-2026-10-22.md','docs/research/button-prev-routing-2026-10-22.md','docs/research/button-next-routing-2026-10-22.md','docs/research/button-play-routing-2026-10-22.md','docs/research/button-volume-routing-2026-10-22.md','scripts/verify_bt_pinmap.py',
 'hardware/rev-c/reports/gpio-check.json','firmware/bluetooth/main/board_pins.h']]
files=list(set(files))
manifest={'integrity_status':'PASS','design_ready':False,
 'scope':'Source integrity of partial board study, not prototype or production acceptance',
 'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(files)}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Verified source links; partial PCB evidence snapshot saved:',len(files),'files')
