"""Execute linked muted codec image with ideal I2C/codec + FIFO/DMA models.
No electrical I2C, analog settling, NVIC entry or cycle-accurate scheduling.
"""
from pathlib import Path
import importlib.util,json,hashlib,struct
from unicorn import UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_R0,UC_ARM_REG_MSP,UC_ARM_REG_SP,UC_ARM_REG_XPSR
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-codec'
spec=importlib.util.spec_from_file_location('frozen_stream_model',ROOT/'scripts/emulate_stm32_stream.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
base.ELF=OUT/'hyottoko-stm32-codec.elf'
I2C=0x40005400;DWT=0xe0001000
class Machine(base.Machine):
    def __init__(self,failure=None):
        self.codec_failure=failure;self.cycles=0;self.dwt_ctrl=0;self.in_irq=False
        self.sai_fraction=0;self.reset_releases=0;self.transactions=[];self.codec_writes=[]
        self.phase='idle';self.left=0;self.tx=[];self.page=0;self.pointer=0
        self.device={};self.status_reads={};self.sr=0;self.cr2=0;self.scl_enabled=False
        super().__init__()
        self.u.mmio_map(I2C&~0xfff,0x1000,self.i2c_read,I2C&~0xfff,self.i2c_write,I2C&~0xfff)
        self.u.mmio_map(DWT,0x1000,self.dwt_read,0,self.dwt_write,0)
        self.u.hook_add(UC_HOOK_BLOCK,self.dispatch)
    def pending(self):
        if self.errors&self.get(base.SAI+16)&5 and 74 in self.irq_enabled:return 'SAI1_IRQHandler'
        if self.get(base.DMA)&self.get(base.CCR)&14 and 56 in self.irq_enabled:return 'DMA2_Channel1_IRQHandler'
        return None
    def dispatch(self,u,address,size,user):
        if not self.in_irq and self.pending():u.emu_stop()
    def run(self,entry,count=40000000):
        self.stopped.clear();pc=entry
        for _ in range(20000):
            self.u.emu_start(pc,0,count=count)
            if self.stopped:return
            irq=self.pending();assert irq,'instruction budget exhausted'
            context=self.u.context_save();self.in_irq=True
            super().call(irq)
            self.in_irq=False;self.stopped.clear();self.u.context_restore(context)
            pc=self.u.reg_read(UC_ARM_REG_PC)|1
        raise AssertionError('IRQ dispatch budget exhausted')
    def boot(self):
        sp=self.word(0x08000000)
        self.u.reg_write(UC_ARM_REG_MSP,sp);self.u.reg_write(UC_ARM_REG_SP,sp);self.u.reg_write(UC_ARM_REG_XPSR,0x1000000)
        self.run(self.word(0x08000004))
        assert self.word(self.syms['hy_diagnostic'])==0x48594f54
        assert self.get(base.GPIO+0x414)&0x2000 # inhibit retained
        return self
    def dwt_read(self,u,offset,size,user):
        assert size==4
        if offset==0:return self.dwt_ctrl
        assert offset==4
        if self.dwt_ctrl&1 and self.codec_failure!='counter_unavailable':
            if not(self.codec_failure=='counter_stalls' and self.cycles>=8000000):
                step=7903;self.cycles=(self.cycles+step)&0xffffffff
                # Nominal clock ratio: two active DMA words per44100 frames/s.
                self.sai_fraction+=step*88200
                words,self.sai_fraction=divmod(self.sai_fraction,79027200)
                self.advance(words,service=False)
        if self.codec_failure=='stream_underrun' and self.cycles>=8000000:self.errors|=1
        return self.cycles
    def dwt_write(self,u,offset,size,value,user):
        assert size==4
        if offset==0:self.dwt_ctrl=value
        elif offset==4:self.cycles=value
        else:raise AssertionError(offset)
    def write(self,u,offset,size,value,bank):
        address=bank+offset
        if address==base.GPIO+0x418 and value&1:
            assert self.state()[0]==2 and self.get(base.SAI)&0x10000
            assert self.get(base.CCR)&1
            self.reset_releases+=1
        super().write(u,offset,size,value,bank)
        # RCC peripheral reset clears controller state; external codec reset
        # is represented by subsequent GPIO low and software reset command.
        if address==base.RCC+0x38 and value&(1<<21):
            self.sr=0;self.phase='idle';self.regs[I2C]=0
    def i2c_read(self,u,offset,size,bank):
        assert size==4;address=bank+offset
        if address==I2C+0x18:
            if self.codec_failure=='busy':return 0x8000
            if self.phase!='idle':
                flags={'nack':16,'bus_error':256,'arbitration':512,'overrun':1024}
                if self.codec_failure in flags:return self.sr|flags[self.codec_failure]
                if self.codec_failure=='tx_stall' and self.phase=='tx':return 0x8000
                if self.codec_failure=='rx_stall' and self.phase=='rx':return 0x8000
                if self.codec_failure=='stop_stall' and self.phase=='stop':return 0x8000
            return self.sr
        if address==I2C+0x24:
            assert self.phase=='rx'
            value=self.codec_read(self.pointer);self.phase='stop';self.sr=32;return value
        return self.get(address)
    def i2c_write(self,u,offset,size,value,bank):
        assert size==4;address=bank+offset;self.events.append((address,value))
        if address==I2C+0x10:assert not self.get(I2C)&1,'TIMINGR written with PE=1'
        self.regs[address]=value
        if address==I2C+4:
            self.cr2=value
            if not value:return
            assert self.get(I2C)&1 and self.get(base.RCC+0x58)&0x3000==0
            assert value&0x3ff==0x30 and value&0x2000 and not value&0x01000800
            count=(value>>16)&255;read=bool(value&1024);auto=bool(value&0x2000000)
            if read:
                assert self.phase=='tc' and count==1 and auto,'read must follow soft-end index write'
                self.phase='rx';self.sr=4|32 # final RXNE/STOP may coexist
            else:
                assert self.phase=='idle' and count in [1,2]
                assert auto==(count==2)
                self.left=count;self.tx=[];self.phase='tx';self.sr=2|0x8000
            self.transactions.append(dict(direction='read' if read else 'write',count=count,autoend=auto))
        elif address==I2C+0x28:
            assert self.phase=='tx' and self.left
            self.tx.append(value&255);self.left-=1
            if not self.left:
                self.pointer=self.tx[0]
                if len(self.tx)==2:
                    self.codec_write(*self.tx);self.phase='stop';self.sr=32
                else:self.phase='tc';self.sr=64|0x8000
        elif address==I2C+0x1c:
            assert value==32;self.sr&=~value;self.phase='idle'
    def codec_write(self,reg,value):
        assert self.get(base.GPIO+0x414)&1,'I2C write while codec held reset'
        assert self.state()[0]==2,'BCLK must continue through codec startup/stop'
        self.codec_writes.append((self.page,reg,value))
        if reg==0:self.page=value;return
        if self.page==0 and reg==1 and value==1:self.device={};self.page=0;return
        self.device[self.page,reg]=value
    def codec_read(self,reg):
        self.status_reads[self.page,reg]=self.status_reads.get((self.page,reg),0)+1
        if self.page==0 and reg==37:
            dac=0x88 if self.device.get((0,63),0)&0xc0==0xc0 else 0
            hp=0x22 if self.device.get((1,9),0)&0x30==0x30 else 0
            if self.codec_failure=='dac_never_ready':dac=0
            return dac|hp
        if self.page==1 and reg==2:
            select=bool(self.device.get((1,10),0)&4)
            if self.codec_failure=='calibration_timeout' and not select:return 0
            return 4
        if self.page==0 and reg==38:return 0x11
        return self.device.get((self.page,reg),0)
    def success(self):
        assert self.stopped[-1]=='hy_boot_idle' and self.word(self.syms['hy_codec_result'])==0
        assert self.word(self.syms['hy_diagnostic']+8)==1 and self.reset_releases==1
        assert self.get(base.GPIO+0x414)&1 and self.state()[0]==2
        assert self.get(I2C+0x10)==0xf0943131 and self.get(I2C)==1
        assert self.get(base.GPIO+0x40c)&0xf000==0 and self.get(base.GPIO+0x404)&0xc0==0xc0
        assert self.get(base.GPIO+0x420)&0xff000000==0x44000000
        assert self.device[0,64]==12 and self.device[0,65]==self.device[0,66]==0xc4
        assert self.status_reads[0,37]>=2 and self.status_reads[1,2]>=2
        assert len(self.output)>100000 and not any(self.output)
        assert self.state()[2]>100 and self.state()[3]>100
    def failed(self):
        assert self.stopped[-1]=='hy_boot_halt'
        assert self.word(self.syms['hy_codec_result'])!=0 and self.word(self.syms['hy_diagnostic']+8)==0
        assert self.get(base.GPIO+0x414)&0x2001==0x2000
        assert self.state()[0]==3 and not self.get(base.SAI)&0x30000 and not self.get(base.CCR)&15

if __name__=='__main__':
    cases=[]
    m=Machine().boot();m.success()
    cases.append(dict(case='muted_start',result='PASS',zero_words=len(m.output),DMA_state=m.state(),I2C_messages=len(m.transactions)))
    print('muted_start PASS',flush=True)
    # Quiet codec stop must complete before the still-running SAI is stopped.
    m.u.reg_write(UC_ARM_REG_R0,m.syms['hy_codec']);m.in_irq=True
    m.u.reg_write(base.UC_ARM_REG_LR,m.return_pc|1);m.in_irq=False
    m.run(m.syms['aic3206_stop'])
    assert m.stopped[-1]=='IRQ_return' and m.u.reg_read(UC_ARM_REG_R0)==0
    assert not m.get(base.GPIO+0x414)&1 and m.state()[0]==2
    assert not m.device[1,9] and m.device[0,63]==0x15
    cases.append(dict(case='codec_stop_keeps_BCLK',result='PASS'));print('codec_stop PASS',flush=True)
    for failure in ['busy','nack','bus_error','arbitration','overrun','tx_stall','rx_stall','stop_stall',
                    'counter_unavailable','counter_stalls','stream_underrun','dac_never_ready','calibration_timeout']:
        m=Machine(failure).boot();m.failed()
        cases.append(dict(case=failure,result='PASS',codec_result=m.word(m.syms['hy_codec_result']),DMA_state=m.state()))
        print(failure,'PASS',flush=True)
    m=Machine().boot();m.success()
    m.cycles=0xffff0000;m.u.mem_write(m.syms['previous_cycle'],struct.pack('<I',m.cycles))
    before=m.word(m.syms['elapsed_ms'])
    for _ in range(30):
        m.u.reg_write(base.UC_ARM_REG_LR,m.return_pc|1);m.run(m.syms['SysTick_Handler'])
    assert m.cycles<0xffff0000 and 0<(m.word(m.syms['elapsed_ms'])-before)&0xffffffff<10
    assert m.word(m.syms['hy_ticks'])==30
    cases.append(dict(case='DWT_wrap_and_SysTick_extension',result='PASS'))
    for handler,code in [('NMI_Handler',1),('HardFault_Handler',2)]:
        m=Machine().boot();m.success();event_start=len(m.events)
        m.run(m.syms[handler]);m.aborted(8,event_start)
        assert m.word(m.syms['hy_diagnostic']+16)==code
        cases.append(dict(case=handler+'_after_codec_release',result='PASS'))
    paths=[Path(__file__),ROOT/'scripts/emulate_stm32_stream.py',base.ELF,base.ELF.with_suffix('.bin')]
    report=dict(status='LINKED_ARM_CODEC_MUTED_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['Ideal I2C events/codec statuses, no electrical waveform or analog power/calibration model',
              'DWT steps and SAI progress model nominal elapsed time; not CPU-cycle or NVIC latency proof',
              'DMA IRQ bodies execute with saved CPU context, no exception entry/stacking',
              'No PCM producer, card/FatFs/MP3/UI or physical sound'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM codec cases PASS')
