from pathlib import Path
import shutil, json
root=Path(__file__).resolve().parents[1]
base=Path.home()/'Library/Application Support/FreeCAD/v1-1'
dest=base/'Mod/FreeCADMCP'
if dest.exists(): raise SystemExit('Addon already exists: refusing to overwrite')
dest.parent.mkdir(parents=True,exist_ok=True)
shutil.copytree(root/'tools/freecad-mcp/addon/FreeCADMCP',dest)
p=base/'freecad_mcp_settings.json'
d=json.loads(p.read_text()) if p.exists() else {}
d.update(auto_start_rpc=True,remote_enabled=False,allowed_ips='127.0.0.1')
p.write_text(json.dumps(d,indent=2)+'\n')
print(dest)
