"""Common Z-plane study for Bluetooth Rev C, not a print-fit certificate."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[1]
stack_path=r/'hardware/stackup-study/stackup.json';stack=json.loads(stack_path.read_text())
led_path=r/'docs/research/sources/status-led.json';led=json.loads(led_path.read_text())
battery_path=r/'docs/research/sources/battery-connection/selection.json';battery=json.loads(battery_path.read_text())
controls_path=r/'docs/research/sources/controls-z-and-card-access.json';controls=json.loads(controls_path.read_text())
outer=4.9;panel=.4;usb_lower=1.;usb_upper=2.76;usb_solder_max=.10
# Balance independent USB lower/upper bounds with an explicit solder scenario.
pcb_top=(outer+usb_lower-usb_upper-usb_solder_max)/2
pcb_thickness=stack['copper_and_dielectric_sum_mm']
# Drawing extrema, plus explicit assumptions rather than hidden clearances.
# USB upper/lower extrema are conservative independent bounds, not a physical
# single worst-case part height. Mounting/PCB tolerances remain unqualified.
objects=[
 {'part':'DM3D-SF microSD socket','bottom':pcb_top,'top':pcb_top+.10+controls['DM3D-SF']['height_max_mm'],
  'source':'Hirose EDC3-156814 sheet1 height1.55+/-0.13; solder0.10 assumed; inserted card/access reviewed separately'},
 {'part':'PTS841 GKP body and assumed peg depth','bottom':pcb_top-controls['PTS841 GKP SMTR LFS']['peg_depth_engineering_reserve_mm'],
  'top':pcb_top+.10+controls['PTS841 GKP SMTR LFS']['height_max_mm'],
  'source':'C&K height1.25+/-0.20; nominal peg0.50, peg reserve0.80 ASSUMED, solder0.10 assumed; actuator/overtravel/printed pusher unqualified'},
 {'part':'PCM12SMTR assumed body and peg envelope','bottom':pcb_top-controls['PCM12SMTR']['peg_depth_engineering_reserve_mm'],
  'top':pcb_top+.10+controls['PCM12SMTR']['height_engineering_reserve_mm'],
  'source':'C&K nominal height1.40 and peg0.50; body1.70 and peg0.80 engineering reserves, NOT manufacturer maxima; solder0.10 assumed; slide clearance unqualified'},
 {'part':'JST ACH assumed reserved body height','bottom':pcb_top,'top':pcb_top+.10+battery['geometry']['engineering_body_height_reserve_mm'],
  'source':'JST nominal mated height 1.4mm; engineering reserve2.0mm and solder0.10mm ASSUMED, not manufacturer maxima; plug/wires/assembly clearance excluded'},
 {'part':'KP-1608SURC status LED','bottom':pcb_top,'top':pcb_top+.10+led['geometry']['maximum_L_W_H_mm'][2],
  'source':'Kingbright V19A p1 explicit height 1.1mm MAX; solder allowance0.10 assumed; optical path not qualified'},
 {'part':'ESP32-MINI-1-N4','bottom':pcb_top,'top':pcb_top+.10+2.55,
  'source':'Espressif v1.8 physical dimensions:2.4+/-0.15; solder allowance0.10 assumed'},
 {'part':'USB4500 shell independent extrema','bottom':pcb_top-usb_lower,'top':pcb_top+usb_upper+usb_solder_max,
  'source':'GCT A1 drawing; underhang0.8+0.2; upper3.36-0.6; solder stand-off0..0.10mm engineering scenario, not a qualified assembly tolerance'},
 {'part':'PCB lower coating proxy with factory thickness tolerance','bottom':pcb_top-pcb_thickness-stack['factory_thickness_tolerance_mm']-stack['cad_uniform_mask_proxy_mm'],'top':pcb_top+stack['cad_uniform_mask_proxy_mm'],
  'source':'JLC04081H-3313 nominal Cu+dielectric0.7992; factory generic tolerance+0.1mm applied conservatively plus mask0.01524mm proxy; mask maximum/definition unqualified'}]
for o in objects:
 o['bottom_gap_mm']=round(o['bottom']-panel,4)
 o['top_gap_mm']=round(outer-panel-o['top'],4)
 o['min_gap_mm']=min(o['bottom_gap_mm'],o['top_gap_mm'])
 # Scenario only: not a claimed PETG printer capability.
 o['min_gap_after_assumed_0p05_panel_and_0p05_plane_errors_mm']=round(o['min_gap_mm']-.05-.05,4)
report={'status':'preliminary common-plane study; NOT qualified','design_ready':False,
 'external_target_mm':[86,54.7,outer],'printed_panel_assumption_mm_each':panel,
 'pcb_top_copper_mm':pcb_top,'pcb_nominal_copper_and_dielectric_mm':pcb_thickness,
 'pcb_cad_all_layer_sum_mm':stack['cad_stack_sum_mm'],'stackup_profile':stack['source_profile'],
 'pcb_plane_selection':'Midpoint of independent USB lower/upper envelope including assumed solder stand-off maximum',
 'usb_solder_standoff_scenario_mm':[0,usb_solder_max],
 'objects':objects,
 'excluded':['external print tolerance and warpage','panel stiffness and closure retention',
 'USB solder/placement and datum correlation','antenna keepout and XY packing',
 'battery and pack protection/NTC','control motion, card insertion/removal and enclosure openings','coatings/decor',
 'component footprints and board cutout validation'],
 'interpretation':'Positive local gaps establish only a candidate top-copper plane. Mask maximum, solder stand-off, factory thickness definition and print tolerances are unqualified. Nothing proves the complete closed case or outer dimensions after printing.',
 'source_sha256':{str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),stack_path,led_path,battery_path,controls_path,r/'docs/datasheets/kingbright-kp-1608surc-v19a.pdf',r/'docs/datasheets/gct-usb4500-drawing.pdf']+[r/d['path'] for d in controls['documents']]}}
(r/'hardware/reports/bluetooth-mechanical-budget.json').write_text(json.dumps(report,indent=2)+'\n')
for o in objects:print(o['part'],o['bottom_gap_mm'],o['top_gap_mm'],'mm gaps bottom/top')
