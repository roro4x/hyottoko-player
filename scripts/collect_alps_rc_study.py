"""Collect aligned RC schematic, copper, nominal part and passive transient evidence."""
from pathlib import Path
import hashlib,json,re

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-rc-study';SIM=ROOT/'simulation/button-rc'
SOURCES=ROOT/'docs/research/sources/alps-rc-study-2026-10-22'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
reports=[OUT/'variant-input.json',OUT/'native-check.json',OUT/'schematic/source-input.json',
         SIM/'model-input.json',SIM/'transient-check.json']
for p in reports:
 r=json.loads(p.read_text());assert not r['design_ready']
 for name,digest in r.get('source_sha256',{}).items():assert sha(ROOT/name)==digest,name
n=json.loads((OUT/'native-check.json').read_text())
assert (n['complete_nets'],n['active_physical_pads'],n['parity_numbered_physical_pads'])==(55,310,336)
assert n['drc_errors']==0 and n['erc_violations']==0 and len(n['series_isolation'])==5
t=json.loads((SIM/'transient-check.json').read_text());assert t['analytical_corners']==64 and t['ngspice_cases']==9
assert t['envelope']['maximum_contact_peak_mA']<12
exe=json.loads((SIM/'button-rc.execution.json').read_text())
assert sha(SIM/'button-rc.dat')==exe['output_sha256'] and sha(SIM/'button-rc.cir')==exe['deck_sha256']
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','hardware/oem-edge-usb-study/artifact-manifest.json',
            'mechanical/five-screw-case-study/artifact-manifest.json','hardware/alps-button-study/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for name,digest in d['files'].items():assert sha(ROOT/name)==digest,name
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
assert (ROOT/'docs/datasheets/yageo-rc0402fr-07330rl-2026.pdf').read_bytes().startswith(b'%PDF-')
for rel in ['schematic/erc.json','schematic/hyottoko-alps-rc.net','schematic/schematic.pdf']:
 assert (OUT/rel).stat().st_mtime>=(OUT/'schematic/storage_controls.kicad_sch').stat().st_mtime
files=[p for folder in [OUT,SIM,SOURCES] for p in folder.rglob('*') if p.is_file()
       and p.name not in ['artifact-manifest.json','resistor-placement.kicad_pcb']
       and p.suffix not in ['.bak','.kicad_prl','.FCBak']]
files += [ROOT/'docs/datasheets/yageo-rc0402fr-07330rl-2026.pdf',
          *[ROOT/'scripts'/s for s in ['build_alps_rc_study.py','build_alps_rc_schematic.py','check_alps_rc_study.py',
                'build_button_rc_simulation.py','analyze_button_rc_simulation.py','render_alps_rc_study.py',
                'collect_alps_rc_study.py','run_ngspice_shared.py']]]
report={'status':'SCHEMATIC_NATIVE_COPPER_PARITY_AND_PASSIVE_RC_PASS_FULL_PROTOTYPE_INCOMPLETE',
        'design_ready':False,'fabrication_ready':False,'mechanical_actuator_qualified':False,
        'battery_selected':False,'prior_manifests_unchanged':prior,
        'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files']),'prior_manifests_unchanged':prior},indent=2))
