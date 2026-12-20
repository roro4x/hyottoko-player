"""Collect reference-model evidence and verify unchanged main design artifacts."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'mechanical/components/cx90m-vst-reference';OUT=ROOT/'mechanical/reports/cx90m-reference'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
gitsha='e0171e122d144ac4402ffeeb0d1d7528b3462e80'
files={'CX90M-16P.step':('VST104_footprints.pretty/3D_models/CX90M-16P.step','a41965121bea347bf574c725de8c2267b5f9fda0'),
       'CX90M-16P.kicad_mod':('VST104_footprints.pretty/CX90M-16P.kicad_mod','8f03b6d79eaf67fb15ef1444dc17e7ee33a421c6'),
       'LICENSE':('LICENSE','114486fd9446c39da1b69101597e25e33877fca6')}
sources=[]
for name,(path,blobsha) in files.items():
    b=(BASE/name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blobsha,name
    sources.append({'local':str((BASE/name).relative_to(ROOT)),
                    'url':f'https://raw.githubusercontent.com/visionspacetec/VST104-Libraries/{gitsha}/{path}',
                    'git_blob_sha1':blobsha,'sha256':sha(BASE/name),'size_bytes':len(b),'unchanged':True})
(BASE/'source.json').write_text(json.dumps({'retrieved_date':'2026-10-22','repository':'visionspacetec/VST104-Libraries',
                                         'commit':gitsha,'license':'CERN-OHL-S-2.0','manufacturer_model_proven':False,
                                         'sources':sources},indent=2)+'\n')
for name in ['inspection.json','z-budget.json']:
    d=json.loads((OUT/name).read_text());assert not d['design_ready']
    for path,h in d['source_sha256'].items():assert sha(ROOT/path)==h,path
execution_path=ROOT/'mechanical/reports/inspect_cx90m_reference.execution.json'
execution=json.loads(execution_path.read_text());assert execution['success'] and execution['returncode']==0
assert execution['source_sha256']==sha(ROOT/'mechanical/inspect_cx90m_reference.py')
main_path=ROOT/'hardware/layout-study/artifact-manifest.json'
main=json.loads(main_path.read_text())
for name,h in main['files'].items():assert sha(ROOT/name)==h,name
cup_path=ROOT/'hardware/blocks/usb/hirose-study/artifact-manifest.json'
cup=json.loads(cup_path.read_text())
for name,h in cup['files'].items():assert sha(ROOT/name)==h,name
paths=[p for p in BASE.iterdir() if p.is_file()]
paths += [p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and not p.name.endswith('.FCBak')]
paths += [ROOT/p for p in ['mechanical/inspect_cx90m_reference.py','scripts/check_cx90m_z_budget.py',
                           'scripts/render_cx90m_z_budget.py','scripts/collect_cx90m_reference.py',
                           'docs/research/cx90m-common-plane-2026-10-22.md']]
paths += [execution_path,main_path,cup_path]
manifest={'status':'REFERENCE_MODEL_AND_INTERVAL_EVIDENCE_PASS','design_ready':False,'main_pcb_modified':False,
          'scope':'Third-party surface measurements and scenario intervals, not controlled Hirose fit or fabrication qualification',
          'main_files_checked':len(main['files']),'coupon_files_checked':len(cup['files']),
          'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'],'files':len(manifest['files']),
                  'main_files_checked':manifest['main_files_checked'],'coupon_files_checked':manifest['coupon_files_checked']},indent=2))
