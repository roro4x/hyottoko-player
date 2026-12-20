"""Run the linked ARM zero-stream image against an explicit FIFO/DMA model.
Peripheral requests and IRQ bodies are ideal events, not cycle-accurate silicon.
"""
from pathlib import Path
import io,json,struct,hashlib,ast,random
from collections import deque
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_CPU_ARM_CORTEX_M4,UC_ARM_REG_MSP,UC_ARM_REG_SP,UC_ARM_REG_XPSR,UC_ARM_REG_LR
from elftools.elf.elffile import ELFFile
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-stream'
ELF=OUT/'hyottoko-stm32-stream.elf'
RCC=0x40021000;PWR=0x40007000;FLASH=0x40022000;GPIO=0x48000000
DMA=0x40020400;CCR=DMA+8;CNDTR=DMA+12;CPAR=DMA+16;CMAR=DMA+20;CSELR=DMA+0xa8
SAI=0x40015404;SR=SAI+20;DR=SAI+28

class Machine:
    def __init__(self,failure=None):
        self.failure=failure;self.regs={RCC:0x63};self.fifo=deque();self.errors=0
        self.irq_enabled=set();self.events=[];self.dma_reads=0;self.cursor=0;self.initial_count=0
        self.pause_dma=False;self.stopped=[];self.output=[]
        elf=ELFFile(io.BytesIO(ELF.read_bytes()))
        self.syms={s.name:s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
        self.u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);self.u.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
        for base,size in [(0x08000000,0x80000),(0x20000000,0x40000),(0x10000000,0x10000),(0xe000e000,0x2000)]:self.u.mem_map(base,size)
        self.u.mem_write(0x20000000,b'\xa5'*0x40000)
        for s in elf.iter_segments():
            if s['p_type']=='PT_LOAD':self.u.mem_write(s['p_paddr'],s.data())
        self.regs[GPIO]=0xabffffff;self.regs[GPIO+0x400]=0xfffffebf;self.regs[GPIO+0x800]=0xffffffff
        for base,size in [(RCC,0x1000),(PWR,0x1000),(FLASH,0x1000),(GPIO,0x1000),(0x40020000,0x1000),(0x40015000,0x1000)]:
            self.u.mmio_map(base,size,self.read,base,self.write,base)
        for name in ['hy_boot_idle','hy_boot_halt']:
            pc=self.syms[name]&~1;self.u.hook_add(UC_HOOK_CODE,self.stop,name,pc,pc)
        self.return_pc=0x0807fff0;self.u.mem_write(self.return_pc,b'\x00\xbf')
        self.u.hook_add(UC_HOOK_CODE,self.stop,'IRQ_return',self.return_pc,self.return_pc)
        self.u.hook_add(UC_HOOK_MEM_WRITE,self.nvic,begin=0xe000e100,end=0xe000e1ff)
    def get(self,address):return self.regs.get(address,0)
    def word(self,address):return struct.unpack('<I',bytes(self.u.mem_read(address,4)))[0]
    def stop(self,u,address,size,name):self.stopped.append(name);u.emu_stop()
    def nvic(self,u,access,address,size,value,user):
        if size!=4:return
        if 0xe000e100<=address<0xe000e110:group=(address-0xe000e100)//4;enable=True
        elif 0xe000e180<=address<0xe000e190:group=(address-0xe000e180)//4;enable=False
        else:return
        for bit in range(32):
            if value&(1<<bit):
                if enable:self.irq_enabled.add(group*32+bit)
                else:self.irq_enabled.discard(group*32+bit)
    def flags(self,value):self.regs[DMA]=self.get(DMA)|value|1
    def fill(self):
        if self.pause_dma or self.failure in ['fifo_timeout','wrong_request']:return
        if not self.get(CCR)&1 or not self.get(SAI)&0x20000:return
        if self.get(CSELR)&15!=1:return
        assert self.get(CPAR)==DR
        config=self.get(CCR)
        assert (config>>8)&3==1 and (config>>10)&3==1,'DMA width is not16-bit'
        assert config&0x10 and config&0x20 and not config&0x40
        # Ideal quarter-threshold TX request: fill until level exceeds2.
        # Bus latency and exact FIFO threshold timing are not modelled.
        while len(self.fifo)<=2:
            index=self.cursor if config&0x80 else 0
            address=self.get(CMAR)+index*2
            value=struct.unpack('<h',bytes(self.u.mem_read(address,2)))[0]
            self.fifo.append(value);self.dma_reads+=1;self.cursor+=1
            self.regs[CNDTR]=self.get(CNDTR)-1
            if self.get(CNDTR)==self.initial_count//2:self.flags(4)
            if self.get(CNDTR)==0:
                self.flags(2);self.regs[CNDTR]=self.initial_count;self.cursor=0
    def read(self,u,offset,size,base):
        assert size==4;address=base+offset;value=self.get(address)
        if address==RCC:
            value&=~(2|0x20000|0x2000000)
            if value&1:value|=2
            if value&0x10000:value|=0x20000
            if value&0x1000000:value|=0x2000000
        elif address==RCC+8:value=(value&~12)|(12 if value&3==3 else 0)
        elif address==PWR+20:value=0
        elif address==CCR and self.failure=='dma_disable':value|=1
        elif address==SAI and self.failure=='sai_disable':value|=0x10000
        elif address==SR:
            self.fill();level=len(self.fifo)
            value=self.errors|((0 if not level else 1 if level<=2 else 2 if level<=4 else 3 if level<=6 else 4 if level<8 else 5)<<16)
        self.regs[address]=value;return value
    def write(self,u,offset,size,value,base):
        assert size==4;address=base+offset;prior=self.get(address)
        self.events.append((address,value));self.regs[address]=value
        if GPIO<=address<GPIO+0xc00:
            bank=GPIO+((address-GPIO)//0x400)*0x400
            assert self.get(RCC+0x4c)&(1<<((bank-GPIO)//0x400))
            if address-bank==0x18:self.regs[bank+0x14]=(self.get(bank+0x14)|(value&0xffff))&~(value>>16)
        if address==RCC+8 and value&3==3:
            assert self.get(RCC)&0x2000000 and self.get(FLASH)&7==4 and self.get(PWR)&0x600==0x200
        if address==CNDTR:
            assert not self.get(CCR)&1;self.initial_count=value;self.cursor=0
        if address==DMA+4:
            old=self.get(DMA)
            self.regs[DMA]=0 if value&1 else old&~value
            if not self.get(DMA)&14:self.regs[DMA]=0
        if address==SAI+4 and value&8:self.fifo.clear();self.regs[address]=value&~8
        if address==SAI+24:self.errors&=~value
        if address==CSELR and self.failure=='wrong_request':self.regs[address]=value&~15
        if address==SAI and value&0x10000 and not prior&0x10000:
            assert self.fifo,'SAI enabled with empty FIFO'
            if self.failure=='clock_at_start':self.errors|=4
            if self.failure=='underrun_at_start':self.errors|=1
    def state(self):return struct.unpack('<4I',bytes(self.u.mem_read(self.syms['hy_stream'],16)))
    def boot(self):
        sp=self.word(0x08000000);reset=self.word(0x08000004)
        for index,name in [(72,'DMA2_Channel1_IRQHandler'),(90,'SAI1_IRQHandler')]:
            assert self.word(0x08000000+4*index)==self.syms[name]
        self.u.reg_write(UC_ARM_REG_MSP,sp);self.u.reg_write(UC_ARM_REG_SP,sp);self.u.reg_write(UC_ARM_REG_XPSR,0x1000000)
        self.u.emu_start(reset,0,count=15000000);assert self.stopped
        assert self.word(self.syms['hy_diagnostic'])==0x48594f54
        assert self.get(GPIO+0x414)&0x2001==0x2000
        if self.failure:
            expected={'dma_disable':1,'sai_disable':2,'fifo_timeout':3,'wrong_request':3,'clock_at_start':7,'underrun_at_start':6}[self.failure]
            assert self.state()[:2]==(3,expected) and self.stopped[-1]=='hy_boot_halt',self.state()
            assert self.word(self.syms['hy_diagnostic']+8)==0
        else:
            assert self.state()==(2,0,0,0) and self.stopped[-1]=='hy_boot_idle',self.state()
            assert self.get(CCR)==0x25bf and self.get(CSELR)&15==1
            assert self.get(CMAR)==self.syms['hy_dma_pcm'] and self.initial_count==1024
            assert (self.get(GPIO)>>16)&63==42 and self.get(GPIO+0x24)&0xfff==0xddd
            assert self.get(SAI+8)==343935 and self.get(SAI+12)==328576
            assert {56,74}<=self.irq_enabled
        return self
    def call(self,name):
        self.stopped.clear();self.u.reg_write(UC_ARM_REG_LR,self.return_pc|1)
        self.u.emu_start(self.syms[name],0,count=200000)
        assert self.stopped[-1]=='IRQ_return',(name,self.stopped)
    def service(self):
        if self.errors&self.get(SAI+16)&5 and 74 in self.irq_enabled:self.call('SAI1_IRQHandler')
        if self.get(DMA)&self.get(CCR)&14 and 56 in self.irq_enabled:self.call('DMA2_Channel1_IRQHandler')
    def advance(self,words,service=True):
        for _ in range(words):
            if self.state()[0]!=2:break
            self.fill()
            if not self.fifo:self.errors|=1
            else:self.output.append(self.fifo.popleft())
            self.fill()
            if service:self.service()
    def aborted(self,reason,event_start):
        assert self.state()[:2]==(3,reason),self.state()
        assert not self.get(SAI)&0x30000 and not self.get(CCR)&15
        assert not {56,74}&self.irq_enabled
        assert self.get(GPIO+0x414)&0x2001==0x2000 and self.word(self.syms['hy_diagnostic']+8)==0
        writes=self.events[event_start:]
        first=next((event for event in writes if event[0] in [GPIO+0x418,SAI,CCR]),None)
        assert first and first[0]==GPIO+0x418,'reset must precede stream disable'

def serial_check(machine,expected):
    source=ROOT/'scripts/check_stm32_wired_serial_audio.py';tree=ast.parse(source.read_text())
    functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['transmit','receive']]
    ns={};exec(compile(ast.Module(body=functions,type_ignores=[]),str(source),'exec'),ns)
    pairs=list(zip(machine.output[::2],machine.output[1::2]));samples=list(zip(expected[::2],expected[1::2]))
    registers=dict(SAI_CR1_DISABLED=machine.get(SAI)&~0x30000,SAI_FRCR=machine.get(SAI+8),SAI_SLOTR=machine.get(SAI+12))
    sd,ws=ns['transmit']([(0,0)]+pairs+[(0,0)],registers);decoded=ns['receive'](sd,ws)
    mismatches=sum(decoded.get((i,ch))!=value for i,p in enumerate(samples,1) for ch,value in zip(['L','R'],p))
    return mismatches,sd,ws

if __name__=='__main__':
    cases=[]
    for failure in ['dma_disable','sai_disable','fifo_timeout','wrong_request','clock_at_start','underrun_at_start']:
        m=Machine(failure).boot();cases.append(dict(case=failure,result='PASS',state=m.state()));print(failure,'PASS',flush=True)
    for patterned in [False,True]:
        m=Machine().boot();prefill=m.dma_reads
        pattern=[random.Random(0x496+i).randrange(-32768,32768) for i in range(1024)]
        if patterned:m.u.mem_write(m.syms['hy_dma_pcm'],struct.pack('<1024h',*pattern))
        m.advance(3072)
        expected=[0 if not patterned or i<prefill else pattern[i%1024] for i in range(3072)]
        assert m.output==expected and m.state()==(2,0,3,3),(len(m.output),m.state())
        mismatch,sd,ws=serial_check(m,expected);assert not mismatch
        cases.append(dict(case='pattern_RAM_probe' if patterned else 'default_zeros',result='PASS',stereo_frames=1536,DMA_transfers=m.dma_reads,state=m.state()))
        if patterned:
            trace=['$timescale 1ps $end','$scope module modeled_SAI $end','$var wire 1 ! BCLK $end','$var wire 1 " WCLK $end','$var wire 1 # SD $end','$upscope $end','$enddefinitions $end']
            for bit,(data,fs) in enumerate(zip(sd[:1024],ws[:1024])):
                for phase in [0,1]:
                    trace+=['#'+str(round((2*bit+phase)*1e12/(2*5644800))),str(phase)+'!']
                    if not phase:trace+=[str(fs)+'"',str(data)+'#']
            (OUT/'dma-to-i2s.vcd').write_text('\n'.join(trace)+'\n')
            m.regs[SAI+12]=(m.get(SAI+12)&0xffff)|(3<<16)
            wrong,_,_=serial_check(m,expected);assert wrong>0
            cases.append(dict(case='negative_adjacent_slots_detected',result='PASS',mismatches=wrong))
        print('pattern' if patterned else 'zeros','1536frames PASS',flush=True)
    for failure,reason in [('dma_error',4),('late_irq',5),('underrun',6),('clock_error',7)]:
        m=Machine().boot();start=len(m.events)
        if failure=='dma_error':m.flags(8);m.service()
        elif failure=='late_irq':m.advance(1024,service=False);m.service()
        elif failure=='underrun':m.pause_dma=True;m.advance(16)
        else:m.errors|=4;m.service()
        m.aborted(reason,start);cases.append(dict(case=failure,result='PASS',state=m.state()));print(failure,'PASS',flush=True)
    for handler,code in [('NMI_Handler',1),('HardFault_Handler',2)]:
        m=Machine().boot();start=len(m.events);m.stopped.clear()
        m.u.emu_start(m.syms[handler],0,count=200000)
        assert m.stopped[-1]=='hy_boot_halt'
        m.aborted(8,start);assert m.word(m.syms['hy_diagnostic']+16)==code
        cases.append(dict(case=handler,result='PASS',state=m.state()))
        print(handler,'PASS',flush=True)
    # Negative control: malformed MINC must be visible in actual transported data.
    m=Machine().boot();prefill=m.dma_reads;m.u.mem_write(m.syms['hy_dma_pcm'],struct.pack('<1024h',*range(1024)));m.regs[CCR]&=~0x80;m.advance(1024)
    expected=[0 if i<prefill else i%1024 for i in range(1024)]
    assert m.output!=expected;cases.append(dict(case='negative_no_MINC_detected',result='PASS'))
    report=dict(status='LINKED_ARM_SAI_DMA_ZERO_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['FIFO/DMA are ideal models, no bus arbitration or cycle-accurate request/interrupt timing',
              'IRQ bodies invoked directly after checking NVIC enables/vectors; no exception stacking',
              'Patterns injected into paused emulated RAM for verification; target firmware supplies only zeros',
              'No producer refill/ownership, codec release, I2C, SPI/card, MP3 or acoustic proof',
              'Stuck acknowledgement failures prove detection, not repair of a faulty physical peripheral'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ELF,ELF.with_suffix('.bin'),ROOT/'scripts/check_stm32_wired_serial_audio.py']})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM/model cases PASS')
