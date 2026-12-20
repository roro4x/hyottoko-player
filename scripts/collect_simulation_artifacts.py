"""Verify provenance links and snapshot simulation evidence; NOT design acceptance."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];SIM=ROOT/'simulation'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
reports=['tlv6710-reference-check','rev-c-guard-frontend-check','tps63031-first-check',
 'tps63031-gear-check','tps3808-g01-timing-check','rev-c-guard-chain-check']
statuses={};links=0
for name in reports:
 report=json.loads((SIM/f'reports/{name}.json').read_text());statuses[name]=report['status']
 assert report['design_ready'] is False
 for p,want in report['source_sha256'].items():
  path=(ROOT/p).resolve();assert path.is_relative_to(ROOT)
  assert sha(path)==want,f'Stale evidence: {name}: {p}'
  links+=1
for name in ['rev-c-guard-frontend','rev-c-guard-chain-surrogate','rev-c-guard-chain-surrogate-fine']:
 d=json.loads((SIM/f'decks/{name}.json').read_text())
 for p,want in d['source_sha256'].items():
  assert sha(ROOT/p)==want,f'Stale deck: {p}'
  links+=1
derivative=json.loads((SIM/'models/TPS3808G01_ngspice.json').read_text())
assert derivative['generator_sha256']==sha(ROOT/'scripts/build_spice_guard_chain.py')
assert derivative['derived_sha256']==sha(SIM/'models/TPS3808G01_ngspice.lib')
original=SIM/'vendor/tps3808/original/SLIM038A/TPS3808G01_PSPICE_TRANS/TPS3808G01_TRANS.lib'
assert derivative['original_sha256']==sha(original)
failed=json.loads((SIM/'reports/tps3808-g01-reference.execution.json').read_text())
assert failed['error_messages'] and not failed['output_exists']
assert failed['deck_sha256']==sha(Path(failed['deck']))
sources=[]
for dev,archive,url in [('tps63031','SLVMBA5','https://www.ti.com/lit/zip/SLVMBA5'),
 ('tlv6710','SNVMBJ4','https://www.ti.com/lit/zip/SNVMBJ4'),
 ('tps3808','SLIM038','https://www.ti.com/lit/zip/slim038'),
 ('sn74lvc1g17','SCEM635','https://www.ti.com/lit/zip/scem635'),
 ('sn74lvc1g06','SCEM643','https://www.ti.com/lit/zip/scem643')]:
 p=SIM/f'vendor/{dev}/{archive}.zip'
 sources.append({'device':dev,'source_url':url,'archive':str(p.relative_to(ROOT)),
  'sha256':sha(p),'original_directory':f'simulation/vendor/{dev}/original'})
files=[p for p in SIM.rglob('*') if p.is_file() and p.name!='artifact-manifest.json']
files += [ROOT/'scripts'/name for name in ['run_ngspice_shared.py','build_simulation_decks.py',
 'build_spice_guard_frontend.py','analyze_spice_reference.py','analyze_spice_first_pass.py',
 'build_spice_guard_chain.py','analyze_spice_guard_chain.py','collect_simulation_artifacts.py']]
manifest={'integrity_status':'PASS','design_ready':False,'hardware_tested':False,
 'scope':'Hashes and provenance consistency only; partial and REVIEW_REQUIRED studies are intentionally preserved. Not full circuit or prototype acceptance.',
 'checked_source_links':links,'study_statuses':statuses,
 'expected_failed_study':'Unmodified TPS3808G01 cannot parse in ngspice; preserved as failed, not passed',
 'vendor_archives':sources,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(files)}}
(SIM/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'integrity_status':'PASS','source_links':links,'files':len(files),'design_ready':False},indent=2))
