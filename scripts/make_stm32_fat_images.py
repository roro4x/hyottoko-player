"""Build independent sparse FAT fixtures without FatFs formatter or disk writes.
Synthetic BPB/FAT/directories contain the existing generated MP3 fixture.
"""
from pathlib import Path
import struct,json,hashlib
R=Path(__file__).resolve().parents[1];OUT=R/'firmware/artifacts/stm32-fatfs-images';OUT.mkdir(exist_ok=True)
PAYLOAD=(R/'firmware/fixtures/stereo44100_128.mp3').read_bytes()
NAMES=['TRACK.MP3','\u041c\u0443\u0437\u044b\u043a\u0430 \u65e5\u672c\u8a9e.mp3','\u754c'*251+'.mp3','ALBUM/Deep song.mp3']
def lfn(name,short):
    checksum=0
    for c in short:checksum=(((checksum&1)<<7)+(checksum>>1)+c)&255
    raw=name.encode('utf-16le');units=list(struct.unpack('<'+'H'*(len(raw)//2),raw));n=(len(units)+12)//13
    units=(units+[0]+[65535]*13)[:n*13];entries=[]
    for i in range(n,0,-1):
        e=bytearray(32);e[0]=i|(64 if i==n else 0);e[11]=15;e[13]=checksum
        for off,value in zip([1,3,5,7,9,14,16,18,20,22,24,28,30],units[(i-1)*13:i*13]):struct.pack_into('<H',e,off,value)
        entries.append(e)
    return entries
def short_entry(name,cluster,size=0,attribute=32):
    e=bytearray(32);e[:11]=name;e[11]=attribute
    struct.pack_into('<H',e,20,cluster>>16);struct.pack_into('<H',e,26,cluster&65535);struct.pack_into('<I',e,28,size);return e
def make(kind,partition):
    fat32=kind==32;total=70000 if fat32 else 8192;base=2048 if partition else 0
    reserved=32 if fat32 else 1;fatsize=600 if fat32 else 32;rootsectors=0 if fat32 else 32
    data=reserved+2*fatsize+rootsectors
    path=OUT/('fat'+str(kind)+('-mbr' if partition else '-sfd')+'.img')
    with path.open('wb') as f:f.truncate((base+total)*512)
    sectors={}
    def put(lba,b):
        for i in range(0,len(b),512):sectors[base+lba+i//512]=bytes(b[i:i+512]).ljust(512,b'\0')
    b=bytearray(512);b[:3]=b'\xeb\x58\x90' if fat32 else b'\xeb\x3c\x90';b[3:11]=b'HYOTTEST'
    struct.pack_into('<HBHBHHBHHHII',b,11,512,1,reserved,2,0 if fat32 else 512,total if total<65536 else 0,248,0 if fat32 else fatsize,63,255,base,total if total>=65536 else 0)
    if fat32:
        struct.pack_into('<IHHIHH',b,36,fatsize,0,0,2,1,6);b[64]=128;b[66]=41;struct.pack_into('<I',b,67,0x48594f54);b[71:82]=b'HYOTTEST   ';b[82:90]=b'FAT32   '
        fs=bytearray(512);struct.pack_into('<I',fs,0,0x41615252);struct.pack_into('<I',fs,484,0x61417272)
        struct.pack_into('<II',fs,488,total-data-3-4*((len(PAYLOAD)+511)//512),4)
        fs[510:]=b'\x55\xaa';put(1,fs);put(7,fs)
    else:b[36]=128;b[38]=41;struct.pack_into('<I',b,39,0x48594f54);b[43:54]=b'HYOTTEST   ';b[54:62]=b'FAT16   '
    b[510:]=b'\x55\xaa';put(0,b)
    if fat32:put(6,b)
    fat=bytearray(fatsize*512)
    def link(c,n):struct.pack_into('<I' if fat32 else '<H',fat,c*(4 if fat32 else 2),n)
    end=0x0fffffff if fat32 else 0xffff;link(0,end-7);link(1,end)
    if fat32:link(2,5);link(5,end)
    link(3,end);root=[];sub=[short_entry(b'.          ',3,attribute=16),short_entry(b'..         ',0,attribute=16)]
    cursor=10;file_clusters=[]
    for index,name in enumerate(NAMES):
        short=[b'TRACK   MP3',b'UNICOD~1MP3',b'MAXNAM~1MP3',b'DEEPSONGMP3'][index]
        chain=list(range(cursor,cursor+2*((len(PAYLOAD)+511)//512),2));cursor=chain[-1]+4
        for i,c in enumerate(chain):link(c,chain[i+1] if i+1<len(chain) else end);put(data+c-2,PAYLOAD[i*512:(i+1)*512])
        file_clusters.append(chain)
        entries=[] if index==0 else lfn(name.split('/')[-1],short)
        entries.append(short_entry(short,chain[0],len(PAYLOAD)))
        (sub if index==3 else root).extend(entries)
    root.append(short_entry(b'ALBUM      ',3,attribute=16))
    rootdata=b''.join(root).ljust(1024,b'\0');put(data+3-2,b''.join(sub))
    if fat32:put(data,rootdata[:512]);put(data+5-2,rootdata[512:])
    else:put(reserved+2*fatsize,rootdata)
    put(reserved,fat);put(reserved+fatsize,fat)
    if partition:
        m=bytearray(512);m[446+4]=12 if fat32 else 6;struct.pack_into('<II',m,454,base,total);m[510:]=b'\x55\xaa';sectors[0]=bytes(m)
    with path.open('r+b') as f:
        for lba,contents in sectors.items():f.seek(lba*512);f.write(contents)
    return dict(path=str(path.relative_to(R)),fat=kind,partition_base=base,sector_count=base+total,data_lba=base+data,file_clusters=file_clusters,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
if __name__=='__main__':
    images=[make(16,False),make(32,False),make(32,True)]
    fnv=2166136261
    for byte in PAYLOAD:fnv=((fnv^byte)*16777619)&0xffffffff
    meta=dict(images=images,paths=['/'+n for n in NAMES],payload='firmware/fixtures/stereo44100_128.mp3',bytes=len(PAYLOAD),fnv32=fnv,sha256=hashlib.sha256(PAYLOAD).hexdigest())
    (OUT/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
    header=['/* Generated fixture expectations, not production playlist. */','#define FIXTURE_BYTES '+str(len(PAYLOAD))+'u','#define FIXTURE_FNV '+str(fnv)+'u','static const char *const fixture_paths[]={']
    for name in meta['paths']:header.append('"'+''.join('\\%03o'%b for b in name.encode())+'",')
    header+=['};'];(OUT/'fixture_paths.h').write_text('\n'.join(header)+'\n')
    print('3 sparse FAT images; payload',len(PAYLOAD),'bytes, fragmented files, UTF-8/LFN255')
