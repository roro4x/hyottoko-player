"""Use the installed MCP package's isolated headless execution helper.
The stdio server's startup RPC probe is avoided while the GUI is unavailable.
Does not restart or access the open FreeCAD GUI or require an unlocked screen.
"""
import sys,json,hashlib,time
from pathlib import Path
from freecad_mcp.headless import run_headless
ROOT=Path(__file__).resolve().parents[1]
def main():
 source=Path(sys.argv[1]).resolve()
 if not source.is_relative_to(ROOT):raise ValueError('Script must be inside project')
 binary=Path('/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd')
 if not binary.exists():raise FileNotFoundError(binary)
 code='__file__ = '+repr(str(source))+'\n'+source.read_text();start=time.monotonic()
 result=run_headless(code,timeout=120,command=[str(binary)])
 result.update({'elapsed_s':time.monotonic()-start,'source':str(source),
  'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
  'engine':str(binary),'engine_sha256':hashlib.sha256(binary.read_bytes()).hexdigest()})
 output=ROOT/'mechanical/reports'/(source.stem+'.execution.json')
 output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
 if not result.get('success'):raise SystemExit(1)
main()
