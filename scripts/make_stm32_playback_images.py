"""Same independently generated FAT layout, one actual MP3 fixture per image."""
from pathlib import Path
import importlib.util,json,hashlib
R=Path(__file__).resolve().parents[1];OUT=R/'firmware/artifacts/stm32-playback-images';OUT.mkdir(exist_ok=True)
spec=importlib.util.spec_from_file_location('fat_builder',R/'scripts/make_stm32_fat_images.py')
fat=importlib.util.module_from_spec(spec);spec.loader.exec_module(fat);fat.OUT=OUT
images=[]
for source in json.loads((R/'firmware/fixtures/manifest.json').read_text()):
    name=source['name'];fat.PAYLOAD=(R/f'firmware/fixtures/{name}.mp3').read_bytes()
    image=fat.make(32,False);path=R/image['path'];target=OUT/(name+'.img');path.rename(target)
    image.update(path=str(target.relative_to(R)),fixture=name,payload=f'firmware/fixtures/{name}.mp3',input_rate=source['rate'],input_channels=source['channels'])
    images.append(image)
name='stereo44100_long';fat.PAYLOAD=(R/'firmware/fixtures/stereo44100_128.mp3').read_bytes()*12
payload=OUT/(name+'.mp3');payload.write_bytes(fat.PAYLOAD)
image=fat.make(32,False);path=R/image['path'];target=OUT/(name+'.img');path.rename(target)
image.update(path=str(target.relative_to(R)),fixture=name,payload=str(payload.relative_to(R)),input_rate=44100,input_channels=2,scope='Repeated diagnostic MP3 stream for refill/IRQ tests; not a gapless audio fixture')
images.append(image)
(OUT/'manifest.json').write_text(json.dumps(dict(images=images),indent=2)+'\n')
print(len(images),'playback images built')
