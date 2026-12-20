"""Collect conditional battery/case evidence without promoting it to a selected BOM part."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parents={}
for directory in ['hardware/pwm-draft','mechanical/pwm-draft','mechanical/side-fastener-study','mechanical/five-screw-case-study','mechanical/right-hook-study','simulation/pwm-operating-study']:
    p=ROOT/directory/'artifact-manifest.json';m=json.loads(p.read_text())
    for rel,h in m['files'].items():assert sha(ROOT/rel)==h,rel
    parents[str(p.relative_to(ROOT))]=sha(p)
groups={
    'mechanical/robiton-fit-study':['mechanical/check_robiton_battery_fit.py'],
    'mechanical/robiton-hook-candidate':['mechanical/build_robiton_hook_candidate.py','mechanical/verify_robiton_hook_candidate.py','scripts/render_robiton_hook_sections.py'],
    'simulation/esp-enable-replay':['scripts/analyze_esp_enable_sequence.py']}
all_files=[]
for directory,scripts in groups.items():
    folder=ROOT/directory;paths=[p for p in folder.iterdir() if p.is_file() and p.name!='artifact-manifest.json' and p.suffix!='.FCBak']
    paths.extend(ROOT/rel for rel in scripts);paths.append(Path(__file__))
    for rel in scripts:
        if not rel.startswith('mechanical/'):continue
        ep=ROOT/'mechanical/reports'/(Path(rel).stem+'.execution.json');e=json.loads(ep.read_text())
        assert e['success'] and e['returncode']==0 and e['source_sha256']==sha(ROOT/rel)
        paths.append(ep)
    for p in paths:
        if p.suffix!='.json' or p.name.endswith('.execution.json'):continue
        r=json.loads(p.read_text())
        for key in ['source_sha256','artifact_sha256']:
            for rel,h in r.get(key,{}).items():assert sha(ROOT/rel)==h,rel
    m={'design_ready':False,'battery_selected':False,'parent_manifest_sha256':parents,
       'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(paths))}}
    manifest=folder/'artifact-manifest.json';manifest.write_text(json.dumps(m,indent=2)+'\n')
    all_files.extend(paths+[manifest])
folder=ROOT/'docs/research/sources/robiton-thin-screen-2026-10-22'
all_files.extend(p for p in folder.iterdir() if p.is_file() and p.name!='artifact-manifest.json')
all_files.append(ROOT/'docs/research/robiton-thin-screen-2026-10-22.md')
master={'design_ready':False,'battery_selected':False,'parent_manifest_sha256':parents,
        'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(all_files))}}
(folder/'artifact-manifest.json').write_text(json.dumps(master,indent=2)+'\n')
print(json.dumps({'files':len(master['files']),'unchanged_parent_manifests':len(parents),'design_ready':False}))
