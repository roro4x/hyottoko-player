"""Exercise the actual POSIX/FatFs-facing playlist scanner on a host filesystem."""
from pathlib import Path
import tempfile,subprocess,json,hashlib
r=Path(__file__).resolve().parents[1]
paths=['firmware/bluetooth/main/playlist.c','firmware/bluetooth/main/playlist.h','firmware/tests/playlist_test.c']
with tempfile.TemporaryDirectory(prefix='hyottoko-playlist-') as d:
 root=Path(d);music=root/'music';(music/'albums').mkdir(parents=True)
 for name in ['z.mp3','A.MP3','albums/c.mp3','albums/b.Mp3','日本語.mp3','ignored.mp30','cover.jpg']:
  (music/name).write_bytes(b'test')
 empty=root/'empty';empty.mkdir();(empty/'not-mp3.txt').touch()
 over=root/'over';over.mkdir()
 for i in range(129):(over/f'{i:03}.mp3').touch()
 exact=root/'exact';exact.mkdir()
 for i in range(128):(exact/f'{i:03}.mp3').touch()
 long_path=root/'long';long_path.mkdir();(long_path/('x'*240+'.mp3')).touch()
 deep=root/'deep';deep.mkdir();level=deep
 for i in range(9):level=level/'dir';level.mkdir()
 exe=root/'playlist'
 flags=['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
 '-fno-omit-frame-pointer','-I'+str(r/'firmware/bluetooth/main')]
 obj=root/'playlist.o'
 subprocess.run(flags+['-Dmalloc=playlist_test_malloc','-Dfree=playlist_test_free','-c',str(r/paths[0]),'-o',str(obj)],check=True)
 subprocess.run(flags+[str(obj),str(r/paths[2]),'-o',str(exe)],check=True)
 res=subprocess.run([str(exe),str(music),str(empty),str(over),str(deep),str(root/'missing'),str(long_path),str(exact)],check=True,capture_output=True,text=True,timeout=30)
print(res.stdout.strip())
report={'status':'PASS','scope':'Actual playlist scanner on host POSIX filesystem under ASan/UBSan; no ESP32/FatFs/SD hardware proof',
 'source_sha256':{p:hashlib.sha256((r/p).read_bytes()).hexdigest() for p in paths},
 'checks':['Recursive scan and extension filter','Deterministic bytewise ordering','UTF-8 filename preservation',
 'Previous/next wrap','Empty/missing directory','128th track accepted; 129th track, path overflow and ninth directory level reject partial list',
 'Injected allocation failure discards partial list and frees owned paths; rescan and repeated clear']}
(r/'firmware/reports/playlist-check.json').write_text(json.dumps(report,indent=2)+'\n')
