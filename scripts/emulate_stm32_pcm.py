"""Linked PCM queue/IRQ copy evidence with ideal FIFO/DMA and codec model.
This scheduling model does not establish physical WCET or bus deadlines.
"""
from pathlib import Path
import importlib.util,json,hashlib,struct
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_R0
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-pcm'
spec=importlib.util.spec_from_file_location('frozen_codec_model',ROOT/'scripts/emulate_stm32_codec.py')
codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
base=codec.base;base.ELF=OUT/'hyottoko-stm32-pcm.elf'
class Machine(codec.Machine):
    def __init__(self):
        self.copy_slow=False;self.dma_stores=[]
        super().__init__()
        self.u.hook_add(UC_HOOK_MEM_WRITE,self.dma_write,begin=self.syms['hy_dma_pcm'],end=self.syms['hy_dma_pcm']+2047)
    def dma_write(self,u,access,address,size,value,user):
        if not self.get(base.CCR)&1:return
        half=(address-self.syms['hy_dma_pcm'])//1024
        current=0 if self.get(base.CNDTR)>512 else 1
        assert half!=current,'store into DMA-active half'
        self.dma_stores.append((half,address,value))
    def dwt_read(self,u,offset,size,user):
        if offset!=4:return super().dwt_read(u,offset,size,user)
        assert size==4
        if self.dwt_ctrl&1:
            step=(6000 if self.copy_slow else 16) if self.in_irq else 7903
            self.cycles=(self.cycles+step)&0xffffffff
            self.sai_fraction+=step*88200
            words,self.sai_fraction=divmod(self.sai_fraction,79027200)
            self.advance(words,service=False)
        return self.cycles
    def call(self,name):
        prior=self.in_irq;self.in_irq=True
        try:super().call(name)
        finally:self.in_irq=prior
    def invoke(self,name,arg=None):
        if arg is not None:self.u.reg_write(UC_ARM_REG_R0,arg)
        self.u.reg_write(base.UC_ARM_REG_LR,self.return_pc|1)
        self.run(self.syms[name]);assert self.stopped[-1]=='IRQ_return'
    def value(self,name):return self.word(self.syms[name])
    def pcm_ready(self):
        self.success();assert self.value('hy_pcm_mode')==1
        assert self.value('hy_pcm_blocks_copied')==0
    def trigger(self,half,n):
        self.regs[base.CNDTR]=n;self.flags(4 if half==0 else 2);self.service()
    def fault(self,reason):
        assert self.state()[:2]==(3,reason),self.state()
        assert self.get(base.GPIO+0x414)&0x2001==0x2000
        assert not self.get(base.CCR)&15 and not self.get(base.SAI)&0x30000
        assert self.value('hy_diagnostic')==0x48594f54 and self.word(self.syms['hy_diagnostic']+8)==0

if __name__=='__main__':
    cases=[];m=Machine().boot();m.pcm_ready();begin=len(m.output)
    for _ in range(64):
        m.advance(512);assert m.state()[0]==2
        m.invoke('hy_pcm_pump')
    assert m.value('hy_pcm_blocks_copied')>=64 and m.value('hy_pcm_filled')==3
    output=m.output[begin:]
    first=next(i for i,v in enumerate(output) if v)
    assert first%2==0
    samples=output[first:];expected=[]
    for frame in range((len(samples)+1)//2):
        value=frame%2048-1024;expected.extend([value,-value])
    assert samples==expected[:len(samples)],'actual DMA output differs from producer order'
    assert len(m.dma_stores)>=64*512
    cases.append(dict(case='64_dynamic_halves',result='PASS',copied=m.value('hy_pcm_blocks_copied'),checked_words=len(samples),inactive_half_stores=len(m.dma_stores)))
    full_output=m.output;m.output=samples[:512]
    mismatch,sd,ws=base.serial_check(m,expected[:512]);assert not mismatch
    original_slots=m.get(base.SAI+12);m.regs[base.SAI+12]=(original_slots&0xffff)|(3<<16)
    mismatch,_,_=base.serial_check(m,expected[:512]);assert mismatch>0
    m.regs[base.SAI+12]=original_slots;m.output=full_output
    trace=['$timescale 1ps $end','$scope module queued_PCM $end','$var wire 1 ! BCLK $end','$var wire 1 " WCLK $end','$var wire 1 # SD $end','$upscope $end','$enddefinitions $end']
    for bit,(data,fs) in enumerate(zip(sd[:1024],ws[:1024])):
        for phase in [0,1]:
            trace+=['#'+str(round((2*bit+phase)*1e12/(2*5644800))),str(phase)+'!']
            if not phase:trace+=[str(fs)+'"',str(data)+'#']
    (OUT/'queued-pcm-i2s.vcd').write_text('\n'.join(trace)+'\n')
    cases.append(dict(case='serial_receiver_and_negative_slots',result='PASS',checked_stereo_frames=256,negative_mismatches=mismatch))
    copied=m.value('hy_pcm_blocks_copied');m.invoke('hy_stream_start')
    assert m.u.reg_read(UC_ARM_REG_R0)==0 and m.value('hy_pcm_blocks_copied')==copied and m.state()[0]==2
    cases.append(dict(case='active_stream_restart_rejected',result='PASS'))
    m.invoke('hy_pcm_enable');assert m.u.reg_read(UC_ARM_REG_R0)==0
    cases.append(dict(case='duplicate_enable_rejected',result='PASS'))
    print('dynamic PCM and ownership PASS',flush=True)
    m.invoke('hy_pcm_request_silence');assert m.u.reg_read(UC_ARM_REG_R0)==1
    m.advance(2048);assert m.value('hy_pcm_mode')==0 and not any(m.output[-1024:])
    m.invoke('aic3206_stop',m.syms['hy_codec'])
    assert m.u.reg_read(UC_ARM_REG_R0)==0 and m.state()[0]==2 and not m.get(base.GPIO+0x414)&1
    cases.append(dict(case='PCM_to_silence_then_codec_stop',result='PASS'))
    m=Machine().boot();m.pcm_ready();m.advance(512*12);m.fault(11)
    assert m.value('hy_pcm_blocks_copied')==8
    cases.append(dict(case='producer_starvation',result='PASS',copied=8));print('starvation PASS',flush=True)
    for name,reason in [('late_margin',12),('wrong_phase',12),('wrong_event',10),('copy_budget',13)]:
        m=Machine().boot();m.pcm_ready();half=m.value('expected_half')
        if name=='copy_budget':m.copy_slow=True;m.advance(512)
        elif name=='wrong_event':m.trigger(half^1,512 if half else 1024)
        elif name=='wrong_phase':m.trigger(half,1024 if half==0 else 512)
        else:m.trigger(half,100 if half==0 else 612)
        m.fault(reason);assert m.value('hy_pcm_blocks_copied')==0
        if name!='copy_budget':assert not m.dma_stores
        cases.append(dict(case=name,result='PASS',DMA_state=m.state(),stores_before_fault=len(m.dma_stores)))
        print(name,'PASS',flush=True)
    for name,reason in [('dma_error',4),('coalesced_flags',5)]:
        m=Machine().boot();m.pcm_ready();m.flags(8 if name=='dma_error' else 6);m.service();m.fault(reason)
        assert not m.dma_stores;cases.append(dict(case=name,result='PASS'))
    report=dict(status='LINKED_DYNAMIC_PCM_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['Ideal bus/peripheral/codec events and direct IRQ calls; no physical CPU/bus WCET proof',
              'DMA stores checked against current CNDTR in model; real race prevention needs bounded latency',
              'Diagnostic ramp only, codec stays muted; no decoder/card/FatFs/UI/resume',
              'Late service can already have emitted stale data before software detects it'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'scripts/emulate_stm32_codec.py',ROOT/'scripts/emulate_stm32_stream.py',base.ELF,base.ELF.with_suffix('.bin')]})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM PCM cases PASS')
