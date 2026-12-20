"""Freeze this operating study and verify its unchanged hardware/model parents."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'simulation/pwm-operating-study'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
parents={}
for rel in ['hardware/pwm-draft/artifact-manifest.json','mechanical/pwm-draft/artifact-manifest.json','simulation/power-mode-diagnostic/artifact-manifest.json']:
    p=ROOT/rel;m=json.loads(p.read_text())
    for name,h in m['files'].items():assert sha(ROOT/name)==h,name
    parents[rel]=sha(p)
r=json.loads((OUT/'operating-check.json').read_text())
for rel,h in r['source_sha256'].items():assert sha(ROOT/rel)==h,rel
assert len(r['cases'])==3
paths=[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json']
paths.extend([Path(__file__),ROOT/'scripts/build_pwm_operating_study.py',ROOT/'scripts/analyze_pwm_operating_study.py',ROOT/'docs/research/retail-battery-decision-2026-10-22.md'])
m={'design_ready':False,'parent_manifest_sha256':parents,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(paths)}}
(OUT/'artifact-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({'files':len(m['files']),'parent_manifests':len(parents),'design_ready':False}))
