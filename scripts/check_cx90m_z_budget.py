"""Reference-model interval screen; no component/printing tolerance certificate."""
from pathlib import Path
import hashlib, json

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mechanical/reports/cx90m-reference'
inspection_path=OUT/'inspection.json'
budget_path=ROOT/'hardware/reports/bluetooth-mechanical-budget.json'
inspection=json.loads(inspection_path.read_text())
budget=json.loads(budget_path.read_text())
assert inspection['alignment']['underside_planes']==18
assert inspection['solids']==0 and inspection['closed_shells']==0
assert not inspection['catalog_comparison']['same_as_official_current_step_proven']
outer=budget['external_target_mm'][2];panel=budget['printed_panel_assumption_mm_each']
pcb_z=budget['pcb_top_copper_mm'];roof=outer-panel
esp=next(o for o in budget['objects'] if o['part']=='ESP32-MINI-1-N4')
esp_above=esp['top']-pcb_z
under=-inspection['aligned_bbox_mm'][2];above=inspection['aligned_bbox_mm'][5]
usb_solder=[0,.1] # engineering scenario, not an assembly guarantee

def margins(main_z,usb_z):
    return {'usb_bottom_mm':usb_z-under+usb_solder[0],
            'usb_top_mm':usb_z+above+usb_solder[1],
            'usb_bottom_gap_mm':usb_z-under+usb_solder[0]-panel,
            'usb_top_gap_mm':roof-usb_z-above-usb_solder[1],
            'esp_top_mm':main_z+esp_above,
            'esp_top_gap_mm':roof-main_z-esp_above}

intervals=[]
for gap in [0,.1,.2]:
    lower=panel+gap+under-usb_solder[0]
    upper=min(roof-gap-esp_above,roof-gap-above-usb_solder[1])
    intervals.append({'assumed_gap_each_mm':gap,'plane_lower_bound_mm':lower,
                      'plane_upper_bound_mm':upper,'signed_interval_width_mm':upper-lower,
                      'feasible_in_reference_scenario':lower<=upper})
assert intervals[0]['feasible_in_reference_scenario']
assert not intervals[1]['feasible_in_reference_scenario']
assert not intervals[2]['feasible_in_reference_scenario']
balanced=(intervals[0]['plane_lower_bound_mm']+intervals[0]['plane_upper_bound_mm'])/2
rows={'existing_plane':margins(pcb_z,pcb_z),
      'balanced_single_plane':margins(balanced,balanced),
      'separate_usb_plane_hypothesis':margins(pcb_z,2.)}
assert rows['existing_plane']['usb_bottom_gap_mm']<0
assert min(rows['balanced_single_plane'][k] for k in ['usb_bottom_gap_mm','esp_top_gap_mm'])>0
assert min(rows['balanced_single_plane'][k] for k in ['usb_bottom_gap_mm','esp_top_gap_mm'])<.04
assert min(rows['separate_usb_plane_hypothesis'][k] for k in ['usb_bottom_gap_mm','usb_top_gap_mm','esp_top_gap_mm'])>.2
paths=[Path(__file__),inspection_path,budget_path,
       ROOT/'docs/datasheets/hirose-cx-catalog-chipdip.pdf',ROOT/'scripts/bluetooth_mechanical_budget.py']
report={'status':'REFERENCE_MODEL_COMMON_PLANE_MARGIN_INSUFFICIENT',
        'design_ready':False,'rejects_all_possible_4p9_cases':False,
        'component_selected':False,'main_pcb_modified':False,
        'basis':'Measured third-party STEP surfaces, not current controlled component tolerances',
        'case_height_mm':outer,'panels_assumed_mm_each':panel,
        'current_top_copper_plane_mm':pcb_z,'esp_max_plus_solder_scenario_mm':esp_above,
        'usb_reference_below_tail_plane_mm':under,'usb_reference_above_tail_plane_mm':above,
        'usb_solder_standoff_scenario_mm':usb_solder,
        'single_plane_intervals':intervals,'balanced_plane_mm':balanced,
        'cases':rows,
        'necessary_screen_for_alternative_at_0p2_gap':{
            'maximum_underhang_mm':roof-.2-esp_above-panel-.2,
            'at_current_plane_max_underhang_mm':pcb_z-panel-.2,
            'at_current_plane_max_above_tail_plane_mm':roof-.2-pcb_z-usb_solder[1]},
        'separate_plane_hypothesis':{'usb_plane_mm':2.,'offset_from_main_plane_mm':2.-pcb_z,
                                   'adopted':False,'electrical_and_mechanical_connection_designed':False},
        'limitations':['Panel0.4 and clearances0.1/0.2 are engineering scenarios, not printer capabilities',
                       'Surface-model bounds are measured, not manufacturer worst-case dimensions',
                       'Single-plane failure here is not a proof that every closed4.9 design is impossible',
                       'Independent datums require an actual sub-board, joints, retention, wire routing and enclosure design',
                       'No body-PCB collision, pin mapping, assembly force or complete enclosure verification'],
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(OUT/'z-budget.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'single_plane_intervals':intervals,'cases':rows},indent=2))
