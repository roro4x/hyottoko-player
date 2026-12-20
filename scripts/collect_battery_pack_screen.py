"""Freeze checked battery-document comparisons and unchanged earlier artifacts."""
from pathlib import Path
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/research/sources/battery-current-screen-2026-10-22'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
r=json.loads((OUT/'pack-current-screen.json').read_text())
for p,h in r['source_sha256'].items():assert sha(ROOT/p)==h,p
assert not r['design_ready'] and not r['pcb_modified'] and not r['order_or_vendor_message_sent']
assert all(not c['bom_selected'] for c in r['candidates'])
assert r['candidates'][1]['pcm_continuous_max_a']==.5
assert r['candidates'][2]['pcm_continuous_max_a']==.2
assert r['candidates'][3]['cell_t_w_l_mm']==[3.8,34.5,52]
prior={}
for rel in ['hardware/layout-study/artifact-manifest.json','mechanical/five-screw-case-study/artifact-manifest.json','simulation/battery-aky0300/artifact-manifest.json']:
 d=json.loads((ROOT/rel).read_text())
 for p,h in d['files'].items():assert sha(ROOT/p)==h,p
 prior[rel]=len(d['files'])
research=ROOT/'docs/research/battery-pack-current-screen-2026-10-22.md'
for link in re.findall(r'\]\(([^)]+)\)',research.read_text()):
 if not link.startswith('http'):assert (research.parent/link).exists(),link
files=[research,ROOT/'docs/research/bluetooth-battery-2026-10-21.md',Path(__file__),ROOT/'scripts/screen_battery_pack_currents.py',
 ROOT/'docs/datasheets/eemb-lp293450-pcm-2017.pdf',*[p for p in OUT.iterdir() if p.is_file() and p.name!='artifact-manifest.json']]
m={'status':'CELL_PCM_IDENTITY_COMPARISON_EVIDENCE_SAVED','design_ready':False,'battery_selected':False,'pcb_modified':False,
 'scope':'Published cell/PCM ratings, source page visual review, supplier inquiry draft; exact RF retail pack not qualified',
 'visually_reviewed_pages':{'docs/datasheets/eemb-lp293450-pcm-2017.pdf':[3,7,8],
 'docs/datasheets/eemb-lp323450-pcm-2018.pdf':[7],'docs/datasheets/eemb-lp323450-cell-current.pdf':[3]},
 'prior_manifests_checked':prior,'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({'status':m['status'],'files':len(m['files']),'prior_manifests_checked':prior},indent=2))
