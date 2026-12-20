"""File->MP3/FIR->DMA linked ARM execution, PCM comparison and work estimates.
Virtual time is not a CPU-cycle model; no physical real-time guarantee.
"""
from pathlib import Path
import importlib.util,json,hashlib,struct,re,bisect
from unicorn import UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_LR
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-playback'
spec=importlib.util.spec_from_file_location('fatfs_model',ROOT/'scripts/emulate_stm32_fatfs.py')
fat=importlib.util.module_from_spec(spec);spec.loader.exec_module(fat)
base=fat.base;base.ELF=OUT/'hyottoko-stm32-playback.elf'
images=json.loads((ROOT/'firmware/artifacts/stm32-playback-images/manifest.json').read_text())['images']
addresses=sorted(int(m.group(1),16) for line in (OUT/'disassembly.txt').read_text().splitlines() if (m:=re.match(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{4}\s+)+\s*[a-z]',line)))
class Machine(fat.Machine):
    def __init__(self,image,corruption=None):
        self.first_pcm=None;self.min_sp=0x20040000;self.metric=None;self.math={'decode':0,'FIR':0}
        self.delay_start=None;self.delayed_once=False
        super().__init__(image,corruption)
        self.entries={self.syms['mp3dec_decode_frame']&~1:'decode',self.syms['sample_rate_process']&~1:'FIR'}
        self.u.hook_add(UC_HOOK_BLOCK,self.profile)
    def profile(self,u,address,size,user):
        self.min_sp=min(self.min_sp,u.reg_read(UC_ARM_REG_SP))
        if self.in_irq or self.pending():return
        if self.metric and address==self.metric[1]:self.metric=None
        if address in self.entries:self.metric=(self.entries[address],u.reg_read(UC_ARM_REG_LR)&~1)
        if self.metric:
            work=bisect.bisect_left(addresses,address+size)-bisect.bisect_left(addresses,address)
            self.math[self.metric[0]]+=work
            self.progress(work) # optimistic one-cycle/instruction workload
    def respond(self):
        if self.corruption=='slow_token' and not self.delayed_once and self.packet[0]&63==17:
            lba=int.from_bytes(bytes(self.packet[1:5]),'big')
            if lba==self.image['data_lba']+self.image['file_clusters'][0][40]-2:
                self.delay_start=self.cycles;self.delayed_once=True
        if self.corruption=='late_crc' and self.packet[0]&63==17:
            lba=int.from_bytes(bytes(self.packet[1:5]),'big')
            wanted=self.image['data_lba']+self.image['file_clusters'][0][40]-2
            if lba==wanted:
                p=self.packet;assert p[5]==fat.sd.crc7(p[:5]);self.commands.append((17,lba));self.response.append(0)
                self.block(self.image_bytes[lba*512:(lba+1)*512],bad=True);return
        return super().respond()
    def exchange(self,out):
        if self.delay_start is not None and self.response and self.response[0]==255:
            if (self.cycles-self.delay_start)&0xffffffff<79027200*120//1000:return 255
            self.delay_start=None
        return super().exchange(out)
    def check_dma_store(self,u,access,address,size,value,user):
        if self.get(base.CCR)&1 and self.first_pcm is None and self.word(self.syms['hy_pcm_mode'])==1:
            half=(address-self.syms['hy_dma_pcm'])//1024;n=self.get(base.CNDTR)
            remaining=n if half==0 else n-512
            assert remaining>0;self.first_pcm=self.dma_reads+remaining
        super().check_dma_store(u,access,address,size,value,user)
    def finish(self):
        assert self.stopped[-1]=='hy_boot_idle' and self.word(self.syms['hy_diagnostic']+8)==1
        assert self.device[0,64]==0,'codec must be unmuted before first PCM'
        for _ in range(2048):
            n=self.get(base.CNDTR);self.advance(n if n<=512 else n-512)
            state=self.word(self.syms['hy_player_state'])
            assert state!=5 and self.state()[0]==2,(state,self.state())
            self.invoke('hy_pcm_pump')
            if self.word(self.syms['hy_player_state'])==3 and self.word(self.syms['hy_pcm_mode'])==0:
                assert self.invoke('hy_player_finish')==1;break
        else:raise AssertionError('playback did not finish')
        assert self.word(self.syms['hy_player_state'])==4 and self.state()[:2]==(0,0)
        assert self.device[0,64]==12 and self.get(base.GPIO+0x414)&0x2001==0x2000
        assert not self.get(base.CCR)&15 and not self.get(base.SAI)&0x30000
        assert bytes(self.u.mem_read(0x20038000-32,32))==b'\xa5'*32,'32KiB stack guard'

if __name__=='__main__':
    cases=[]
    for image in images:
        m=Machine(image).boot();m.finish()
        path=OUT/(image['fixture']+'.expected.pcm');raw=path.read_bytes();expected=struct.unpack('<'+'h'*(len(raw)//2),raw)
        assert m.first_pcm is not None
        actual=m.output[m.first_pcm:m.first_pcm+len(expected)];assert len(actual)==len(expected)
        maximum=max(abs(a-b) for a,b in zip(actual,expected));assert maximum<=2,(image['fixture'],maximum)
        assert not any(m.output[:m.first_pcm]) and not any(m.output[m.first_pcm+len(expected):])
        seconds=len(expected)/2/44100
        cases.append(dict(case=image['fixture'],result='PASS',output_frames=len(expected)//2,max_abs_error=maximum,
          observed_stack_bytes=0x20040000-m.min_sp,math_basic_block_instruction_estimate=m.math,
          math_instruction_estimate_per_output_second=sum(m.math.values())/seconds,
          PCM_words=len(actual),inactive_DMA_stores=m.inactive_dma_stores))
        print(image['fixture'],'file->PCM->normal stop PASS',maximum,'LSB',flush=True)
    for corruption in ['fat_size','file_crc']:
        m=Machine(images[0],corruption).boot()
        assert m.stopped[-1]=='hy_boot_halt' and m.word(m.syms['hy_player_state'])==5
        assert m.state()[:2]==(3,16) and m.get(base.GPIO+0x414)&0x2001==0x2000
        cases.append(dict(case=corruption,result='PASS'))
    m=Machine(images[-1],'late_crc').boot()
    assert m.device[0,64]==0
    for _ in range(512):
        n=m.get(base.CNDTR);m.advance(n if n<=512 else n-512);m.invoke('hy_pcm_pump')
        if m.word(m.syms['hy_player_state'])==5:break
    else:raise AssertionError('late CRC was not reached')
    assert m.first_pcm is not None and m.state()[:2]==(3,16)
    assert m.get(base.GPIO+0x414)&0x2001==0x2000 and not m.get(base.CCR)&15
    cases.append(dict(case='late_CRC_while_playing',result='PASS'))
    m=Machine(images[-1],'slow_token').boot();m.finish();assert m.delayed_once
    raw=(OUT/(images[-1]['fixture']+'.expected.pcm')).read_bytes();expected=struct.unpack('<'+'h'*(len(raw)//2),raw)
    actual=m.output[m.first_pcm:m.first_pcm+len(expected)]
    assert len(actual)==len(expected) and max(abs(a-b) for a,b in zip(actual,expected))<=2
    cases.append(dict(case='120ms_SD_token_delay_while_playing',result='PASS',output_frames=len(expected)//2))
    paths=[Path(__file__),ROOT/'scripts/emulate_stm32_fatfs.py',ROOT/'scripts/emulate_stm32_sd.py',ROOT/'scripts/emulate_stm32_codec.py',ROOT/'scripts/emulate_stm32_stream.py',base.ELF,base.ELF.with_suffix('.bin'),ROOT/'firmware/artifacts/stm32-playback-images/manifest.json']
    report=dict(status='LINKED_FILE_MP3_PCM_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['Includes repeated diagnostic long stream, not all media/rates or physical continuous-playback proof',
              'Math blocks advance nominal time at optimistic one-cycle/instruction; not cycle count or WCET',
              'Direct IRQ calls, ideal SPI/SD/codec, no NVIC stacking or analog/hardware audio proof',
              'Observed stack and guard cover these executions, not all MP3 inputs or real exceptions',
              'No UI/playlist/resume; malformed MP3 may resynchronize/drop frames rather than classify truncation'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM playback cases PASS')
