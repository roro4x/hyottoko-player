"""Freeze button audit evidence and verify source links/hashes; no adoption."""
from pathlib import Path
import hashlib, json, re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'docs/research/sources/top-button-study-2026-10-22'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
screen = json.loads((OUT/'candidate-screen.json').read_text())
assert not screen['design_ready'] and not screen['replacement_adopted']
for name, digest in screen['source_sha256'].items():
    assert sha(ROOT/name) == digest, name
execution = ROOT/'mechanical/reports/check_top_button_candidates.execution.json'
e = json.loads(execution.read_text())
assert e['success'] and e['returncode'] == 0
assert e['source_sha256'] == sha(ROOT/'mechanical/check_top_button_candidates.py')
for rel in screen['prior_manifests_unchanged']:
    for name, digest in json.loads((ROOT/rel).read_text())['files'].items():
        assert sha(ROOT/name) == digest, name
doc = ROOT/'docs/research/top-button-drive-2026-10-22.md'
for link in re.findall(r'\]\(([^)]+)\)', doc.read_text()):
    if not link.startswith('http'):
        assert (doc.parent/link).exists(), link
for filename in ['ck-kmr2-lcsc.pdf','ck-pts820-lcsc.pdf']:
    assert (ROOT/'docs/datasheets'/filename).read_bytes().startswith(b'%PDF-')
retail = (OUT/'zener-kmr221.txt').read_text()
assert 'Сейчас нет на складах' in retail and 'По запросу' in retail
files = [p for p in OUT.iterdir() if p.is_file() and p.name != 'artifact-manifest.json']
files += [doc, execution, ROOT/'mechanical/check_top_button_candidates.py',
          ROOT/'scripts/screen_top_button_candidates.py', Path(__file__).resolve(),
          ROOT/'docs/datasheets/ck-kmr2-lcsc.pdf', ROOT/'docs/datasheets/ck-pts820-lcsc.pdf']
manifest = {'status':'DIRECT_DRIVE_CONFLICT_IDENTIFIED_REPLACEMENT_NOT_ADOPTED',
            'design_ready':False, 'replacement_adopted':False,
            'retail_purchase_confirmed':False, 'supplier_contacted':False,
            'scope':'Native nominal STEP measurement, analytic electrical corners, pusher interference and retail evidence',
            'prior_manifests_unchanged':screen['prior_manifests_unchanged'],
            'files':{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(files))}}
(OUT/'artifact-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'status':manifest['status'], 'files':len(manifest['files']),
                  'prior_manifests_unchanged':manifest['prior_manifests_unchanged']},indent=2))
