"""Recreate portable first-study decks; preserve explicit limited scope."""
from pathlib import Path
import subprocess,sys,json
from sexp import loads,child,children
ROOT=Path(__file__).resolve().parents[1]
n=loads((ROOT/'hardware/rev-c/reports/hyottoko-bt-rev-c.net').read_text())
comps={child(c,'ref')[1]:c for c in children(child(n,'components'),'comp')}
for ref in ['C3','C4','C19','C6','C7','C8','C11']:
 assert child(comps[ref],'value')[1]=='10u 10V X5R',ref
assert child(comps['L1'],'value')[1].startswith('1.5u')
for name in ['tlv6710-vendor-reference','tps63031-first-transient']:
 src=ROOT/f'simulation/templates/{name}.cir.in'
 (ROOT/f'simulation/decks/{name}.cir').write_text(src.read_text().replace('@PROJECT_ROOT@',str(ROOT)))
subprocess.run([sys.executable,str(ROOT/'scripts/build_spice_guard_frontend.py')],check=True)
print('First studies regenerated; nominal bulk values still match Rev C, not a full supply model')
