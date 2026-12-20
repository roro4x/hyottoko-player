"""Run real FatFs/SD/SPI ARM code over independently generated FAT images.
Uses the prior explicit SPI/codec/audio model, not physical hardware.
"""
from pathlib import Path
import importlib.util,json,hashlib,struct
from unicorn.arm_const import UC_ARM_REG_R0
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-fatfs'
spec=importlib.util.spec_from_file_location('sd_model',ROOT/'scripts/emulate_stm32_sd.py')
sd=importlib.util.module_from_spec(spec);spec.loader.exec_module(sd)
sd.base.ELF=OUT/'hyottoko-stm32-fatfs.elf';base=sd.base
fixtures=json.loads((ROOT/'firmware/artifacts/stm32-fatfs-images/manifest.json').read_text())
class Machine(sd.Machine):
    def __init__(self,image,corruption=None):
        self.image=image;self.corruption=corruption
        self.image_bytes=(ROOT/image['path']).read_bytes()
        super().__init__()
    def respond(self):
        if self.packet[0]&63!=17:return super().respond()
        p=self.packet;assert p[5]==sd.crc7(p[:5]);lba=int.from_bytes(bytes(p[1:5]),'big')
        self.commands.append((17,lba));self.response.append(0)
        payload=bytearray(self.image_bytes[lba*512:(lba+1)*512].ljust(512,b'\0'))
        if lba==self.image['partition_base']:
            if self.corruption=='signature':payload[510:]=b'\0\0'
            if self.corruption=='fat_size':struct.pack_into('<I',payload,36,0x200000)
        file_lba=self.image['data_lba']+self.image['file_clusters'][0][0]-2
        self.block(payload,bad=self.corruption=='file_crc' and lba==file_lba)
    def call(self,name):
        prior=self.in_irq;self.in_irq=True
        try:super().call(name)
        finally:self.in_irq=prior
    def invoke(self,name):
        self.u.reg_write(base.UC_ARM_REG_LR,self.return_pc|1);self.run(self.syms[name])
        assert self.stopped[-1]=='IRQ_return';return self.u.reg_read(UC_ARM_REG_R0)
    def correct_file(self):
        assert self.word(self.syms['hy_fs_bytes'])==fixtures['bytes']
        assert self.word(self.syms['hy_fs_fnv'])==fixtures['fnv32']
        assert self.word(self.syms['hy_fs_entries'])==4
    def successful(self):
        sd.codec.Machine.success(self)
        assert self.word(self.syms['hy_fs_result'])==0
        assert self.word(self.syms['hy_fs_kind'])==(2 if self.image['fat']==16 else 3)
        self.correct_file()
    def path(self,path):
        encoded=path.encode()+b'\0';assert len(encoded)<=1024
        self.u.mem_write(self.syms['hy_fs_path'],encoded)
        return self.invoke('hy_fs_probe')
if __name__=='__main__':
    cases=[]
    for image in fixtures['images']:
        m=Machine(image).boot();m.successful()
        cases.append(dict(case=Path(image['path']).stem,result='PASS',MP3_bytes=fixtures['bytes'],fnv32=fixtures['fnv32'],SPI_sector_reads=sum(c==17 for c,a in m.commands)))
        # Keep clocking zeros while re-running diagnostic file operations.
        assert m.invoke('hy_pcm_request_silence')==1;m.advance(3072)
        assert m.word(m.syms['hy_pcm_mode'])==0
        for path in fixtures['paths'][1:]:
            assert m.path(path)==0;m.correct_file()
        cases.append(dict(case=Path(image['path']).stem+'_unicode_LFN255_subdir',result='PASS'))
        assert m.path('/MISSING.MP3')==4
        cases.append(dict(case=Path(image['path']).stem+'_missing_file',result='PASS'))
        print(Path(image['path']).stem,'mount/files/LFN PASS',flush=True)
    for corruption,wanted in [('signature',13),('fat_size',13),('file_crc',1)]:
        m=Machine(fixtures['images'][1],corruption).boot()
        assert m.stopped[-1]=='hy_boot_halt' and m.word(m.syms['hy_fs_result'])==wanted
        assert m.get(base.GPIO+0x414)&0x2001==0x2000 and m.state()[:2]==(3,15)
        assert not m.get(base.CCR)&15 and not m.get(base.SAI)&0x30000
        cases.append(dict(case=corruption,result='PASS',FRESULT=wanted))
        print(corruption,'PASS',flush=True)
    paths=[Path(__file__),ROOT/'scripts/emulate_stm32_sd.py',ROOT/'scripts/emulate_stm32_codec.py',ROOT/'scripts/emulate_stm32_stream.py',base.ELF,base.ELF.with_suffix('.bin'),ROOT/'firmware/artifacts/stm32-fatfs-images/manifest.json']
    report=dict(status='LINKED_ARM_FATFS_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['Generated FAT images, ideal SPI/SD/codec, nominal time, no physical card or CPU WCET proof',
              'Reads real MP3 bytes but does not decode/play them; codec stays muted',
              'Re-probes run in SILENCE, full decoder/SD/PCM buffering remains unqualified',
              'Static non-reentrant FatFs workspace; one foreground filesystem caller only'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM filesystem cases PASS')
