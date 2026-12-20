"""Provisional FDM Z budgets, not a fit certificate or print calibration.
Dimensions read from manufacturer drawings; clearances are design assumptions.
"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
target=4.9
panel=.6
gap=.2
envelopes=[
 {'part':'Contact PJ-S3246-S124 body','max_z_mm':3.9+.2,
  'source':'contact-pj-s3246.pdf R1, height3.9 general up to5 +/-0.2; datum tolerances still open'},
 {'part':'SJ-3502-SMT-TR body','max_z_mm':4.15+.1,
  'source':'samesky-sj-3502.pdf p2, 4.15 with general X.XX +/-0.10'},
 {'part':'SJ-3502-SMT-TR front','max_z_mm':4.5+.1,
  'source':'samesky-sj-3502.pdf p2, diameter 4.50 +/-0.10'},
 {'part':'USB4500 shell','max_z_mm':3.16+.2,
  'source':'gct-usb4500-drawing.pdf p1, 3.16 general X.XX +/-0.20'},
]
for item in envelopes:
 item['required_z_with_panels_mm']=round(item['max_z_mm']+2*panel+2*gap,3)
 item['excess_over_target_mm']=round(item['required_z_with_panels_mm']-target,3)
 item['fits_assumed_continuous_panels']=item['excess_over_target_mm']<=0
# These are sensitivity scenarios, not qualified print profiles. Keep the
# component tolerance inside max_z and the assembly/print allowance outside it.
scenarios=[]
for panel_thickness, clearance in [(.6,.2),(.4,.1),(.3,.1),(.2,.1)]:
 limit=round(target-2*panel_thickness-2*clearance,3)
 scenarios.append({'panel_mm_each':panel_thickness,
  'clearance_mm_each':clearance,'maximum_component_z_mm':limit,
  'print_and_strength_validated':False,
  'results':[{'part':item['part'],
    'margin_mm':round(limit-item['max_z_mm'],3),
    'envelope_only_pass':limit>=item['max_z_mm']}
   for item in envelopes]})
contact_tolerances=[]
for inward_print,axis_error in [(0,0),(.025,.025),(.05,.05),(.1,.05),(.1,.1)]:
 remaining=round((target-2*.3-4.1)/2-inward_print-axis_error,4)
 contact_tolerances.append({'panel_inward_error_mm_each':inward_print,
  'jack_vertical_position_error_mm':axis_error,'minimum_one_sided_gap_mm':remaining,
  'collision_free_by_assumptions':remaining>=0,
  'retains_0p05_clearance':remaining>=.05,'validated_print_profile':False})
report={'status':'preliminary; no final case design; wired version',
 'contact_closed_coupon_tolerance_sensitivity':contact_tolerances,
 'target_z_mm':target,
 'user_constraints':{'fully_enclosed_printed_case':True,
  'face_windows_allowed':False,'film_panels_allowed':False,
  'thickness_increase_allowed':False},
 'closed_panel_scenarios':scenarios,
 'assumptions':{'panel_mm_each':panel,'clearance_mm_each':gap,
  'printer':'unknown FDM; user allows provisional 0.4 mm nozzle, PETG',
  'panel_note':'Horizontal cover thickness, not vertical perimeter width.',
  'excluded':['printed dimensional error','PCB bow and thickness tolerance',
              'solder stand-off tolerance','decorative coating','assembly load and stiffness']},
 'envelopes':envelopes,'design_ready':False,
 'interpretation':'Envelope-only screening. Mid-mount PCB placement and lower protrusion require separate stackup verification. Positive excess rejects this assumed enclosure stack, not every possible 4.9 mm design. Even a positive margin is not acceptance: nominal envelope must leave a separate tolerance budget for printing, soldering and assembly. The 0.6/0.2 scenario leaves 3.3 mm, less than the plug diameter, so it cannot be the universal jack selection requirement.'}
out=ROOT/'hardware/reports';out.mkdir(exist_ok=True)
(out/'wired-mechanical-budget.json').write_text(json.dumps(report,indent=2)+'\n')
for item in envelopes:print(item['part'],item['required_z_with_panels_mm'],'mm with assumed panels/gaps')
