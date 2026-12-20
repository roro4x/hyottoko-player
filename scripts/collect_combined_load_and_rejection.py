"""Freeze completed combined-load and tolerance-rejection evidence with unchanged parents."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parents={}
for directory in ['hardware/pwm-draft','mechanical/robiton-hook-candidate','simulation/pwm-operating-study']:
    p=ROOT/directory/'artifact-manifest.json';m=json.loads(p.read_text())
    for rel,h in m['files'].items():assert sha(ROOT/rel)==h,rel
    parents[str(p.relative_to(ROOT))]=sha(p)
groups={
    'simulation/combined-load-study':['scripts/build_combined_load_study.py','scripts/analyze_combined_load_study.py'],
    'mechanical/robiton-tolerance-rejection':['mechanical/check_robiton_tolerance_rejection.py']}
all_files=[]
for directory,scripts in groups.items():
    folder=ROOT/directory;paths=[p for p in folder.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and p.suffix!='.FCBak']
    paths.extend(ROOT/rel for rel in scripts);paths.append(Path(__file__))
    for rel in scripts:
        if not rel.startswith('mechanical/'):continue
        ep=ROOT/'mechanical/reports'/(Path(rel).stem+'.execution.json');e=json.loads(ep.read_text())
        assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/rel);paths.append(ep)
    for p in paths:
        if p.suffix!='.json' or p.name.endswith('.execution.json'):continue
        r=json.loads(p.read_text())
        for key in ['source_sha256','artifact_sha256']:
            for rel,h in r.get(key,{}).items():assert sha(ROOT/rel)==h,rel
    m={'design_ready':False,'parent_manifest_sha256':parents,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
    manifest=folder/'artifact-manifest.json';manifest.write_text(json.dumps(m,indent=2)+'\n');all_files.extend(paths+[manifest])
for directory,note in [('docs/research/sources/sd-load-budget-2026-10-22','docs/research/sd-load-budget-2026-10-22.md'),
                       ('docs/research/sources/robiton-tolerance-rejection-2026-10-22','docs/research/robiton-tolerance-rejection-2026-10-22.md')]:
    folder=ROOT/directory
    paths=[p for p in folder.iterdir() if p.is_file() and p.name!='artifact-manifest.json']+[ROOT/note,Path(__file__)]
    m={'design_ready':False,'parent_manifest_sha256':parents,
       'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths+all_files))}}
    (folder/'artifact-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
    print(json.dumps({'manifest':str(folder.relative_to(ROOT)),'files':len(m['files'])}))
