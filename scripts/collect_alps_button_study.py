"""Freeze ALPS PCB/evidence study without changing prior revision manifests."""
from pathlib import Path
import hashlib,json,re

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'hardware/alps-button-study'
SOURCES=ROOT/'docs/research/sources/alps-button-study-2026-10-22'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['variant-input.json','native-check.json']:
 r=json.loads((OUT/name).read_text());assert not r['design_ready']
 for p,h in r['source_sha256'].items():assert sha(ROOT/p)==h,p
r=json.loads((OUT/'native-check.json').read_text())
assert (r['drc_errors'],r['drc_warnings'],r['unconnected'],r['complete_nets'],r['active_physical_pads'])==(0,2,0,50,300)
assert r['tracks_vias']==1194 and r['original_tracks_vias_unchanged']
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','hardware/oem-edge-usb-study/artifact-manifest.json',
            'mechanical/five-screw-case-study/artifact-manifest.json',
            'docs/research/sources/top-button-study-2026-10-22/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
for link in re.findall(r'\]\(([^)]+)\)',(OUT/'README.md').read_text()):
 if not link.startswith('http'):assert (OUT/link).exists(),link
retail=(SOURCES/'eicom-skrp.txt').read_text()
assert '528 упаковок' in retail and '620' in retail and '10 шт. в упаковке' in retail and '3-6 недель' in retail
assert (ROOT/'docs/datasheets/alps-skrpace010-spec.pdf').read_bytes().startswith(b'%PDF-')
files=[p for folder in [OUT,SOURCES] for p in folder.rglob('*') if p.is_file() and p.name!='artifact-manifest.json' and p.suffix not in ['.bak','.kicad_prl']]
files += [ROOT/'docs/datasheets/alps-skrpace010-spec.pdf',
          *[ROOT/'scripts'/p for p in ['build_alps_button_study.py','check_alps_button_study.py',
              'render_alps_button_study.py','collect_alps_button_study.py']]]
report={'status':'ALPS_TOP_PUSH_NATIVE_PCB_CANDIDATE_PASS_ACTUATOR_AND_RC_OPEN',
        'design_ready':False,'fabrication_ready':False,'main_revision_changed':False,
        'retail_offer_documented':True,'actual_order_placed':False,
        'actuator_qualified':False,'capacitive_contact_switching_qualified':False,
        'prior_manifests_unchanged':prior,
        'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'files':len(report['files']),'prior_manifests_unchanged':prior},indent=2))
