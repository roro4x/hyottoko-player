"""Fetch manufacturer documentation, record URLs and SHA-256 hashes."""
from pathlib import Path
import urllib.request,hashlib,json,datetime
ROOT=Path(__file__).resolve().parents[1];D=ROOT/'docs/datasheets';D.mkdir(exist_ok=True)
urls={
 'esp32-mini-1.pdf':'https://www.espressif.com/sites/default/files/documentation/esp32-mini-1_datasheet_en.pdf',
 'esp32-hardware-guidelines.pdf':'https://www.espressif.com/sites/default/files/documentation/esp32_hardware_design_guidelines_en.pdf',
 'bq24074.pdf':'https://www.ti.com/lit/ds/symlink/bq24074.pdf',
 'tps63031.pdf':'https://www.ti.com/lit/ds/symlink/tps63031.pdf',
 'bss84.pdf':'https://assets.nexperia.com/documents/data-sheet/BSS84.pdf',
 '2n7002.pdf':'https://assets.nexperia.com/documents/data-sheet/2N7002.pdf',
 'hirose-dm3d-sf-drawing.pdf':'https://static.chipdip.ru/lib/930/DOC036930988.pdf',
}
manifest=[]
for name,url in urls.items():
 p=D/name
 try:
  if p.exists(): data=p.read_bytes()
  else:
   req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
   with urllib.request.urlopen(req,timeout=25) as f: data=f.read()
   if not data.startswith(b'%PDF-'): raise ValueError('Response is not PDF')
   p.write_bytes(data)
  manifest.append({'file':name,'url':url,'checked':'2026-10-21','sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'status':'downloaded'})
  print(name,len(data))
 except Exception as e:
  manifest.append({'file':name,'url':url,'status':'failed','error':str(e)});print(name,str(e))
(D/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
