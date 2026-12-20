"""Generate original synthetic signals, then encode MP3 with lameenc 1.8.1.
Generated test audio is dedicated to CC0; no third-party music is included.
"""
from pathlib import Path
import math, struct, json, hashlib
import lameenc

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/fixtures';OUT.mkdir(parents=True,exist_ok=True)
cases=[('stereo44100_128',44100,2,128),('stereo48000_320',48000,2,320),
       ('stereo32000_192',32000,2,192),('mono22050_64',22050,1,64)]
manifest=[];arrays=[];entries=[]
for name,rate,channels,bitrate in cases:
    count=round(rate*.35)
    data=bytearray()
    for i in range(count):
        for ch in range(channels):
            frequency=(997,1511)[ch];amplitude=(.25,.15)[ch]
            sample=round(32767*amplitude*math.sin(2*math.pi*frequency*i/rate))
            data.extend(struct.pack('<h',sample))
    enc=lameenc.Encoder();enc.set_bit_rate(bitrate);enc.set_in_sample_rate(rate)
    enc.set_channels(channels);enc.set_quality(2)
    mp3=bytes(enc.encode(bytes(data))+enc.flush())
    (OUT/(name+'.mp3')).write_bytes(mp3)
    manifest.append(dict(name=name,rate=rate,channels=channels,bitrate_kbps=bitrate,
                         input_frames=count,sha256=hashlib.sha256(mp3).hexdigest(),
                         bytes=len(mp3),signal_hz=[997,1511][:channels],
                         peak_amplitude=[.25,.15][:channels],license='CC0-1.0'))
    hexlines=['    '+','.join('0x%02x'%x for x in mp3[i:i+20])+',' for i in range(0,len(mp3),20)]
    arrays.append('static const unsigned char '+name+'[] = {\n'+'\n'.join(hexlines)+'\n};')
    entries.append('{"'+name+'",'+name+',sizeof('+name+'),'+str(rate)+','+str(channels)+'}')
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
(OUT/'vectors.h').write_text('/* Generated original synthetic audio. CC0-1.0. */\n'+
    '\n'.join(arrays)+'\nstatic const struct fixture fixtures[] = {\n'+',\n'.join(entries)+'\n};\n')
print('Generated',len(cases),'MP3 fixtures;',sum(r['bytes'] for r in manifest),'compressed bytes')
