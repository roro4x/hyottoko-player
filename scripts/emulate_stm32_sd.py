"""Execute linked SD sector diagnostic with ideal SPI/SD and existing audio model.
No electrical signal, SD controller timing guarantee or bus arbitration model.
"""
from pathlib import Path
import importlib.util,json,hashlib,struct,binascii
from collections import deque
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-sd'
spec=importlib.util.spec_from_file_location('codec_model',ROOT/'scripts/emulate_stm32_codec.py')
codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
base=codec.base;base.ELF=OUT/'hyottoko-stm32-sd.elf'
SPI=0x40013000
def crc7(packet):
    rem=0
    for byte in packet:
        for bit in range(7,-1,-1):
            rem=(rem<<1)|((byte>>bit)&1)
            if rem&128:rem^=0x89
    for _ in range(7):
        rem<<=1
        if rem&128:rem^=0x89
    return (rem<<1)|1
assert crc7(bytes([0x40,0,0,0,0]))==0x95
assert binascii.crc_hqx(b'123456789',0)==0x31c3
class Machine(codec.Machine):
    def __init__(self,failure=None,v2=True,hc=True):
        self.sd_failure=failure;self.inserted=failure!='absent';self.v2=v2;self.hc=hc
        self.selected=False;self.packet=[];self.response=deque();self.commands=[];self.idle=True;self.app=False
        self.crc_enabled=False;self.init_polls=0;self.high_clocks=0;self.byte_count=0
        self.rx=None;self.busy_reads=0;self.payload=False;self.freeze_counter=False
        self.rates=[];self.inactive_dma_stores=0
        super().__init__()
        self.u.mmio_map(SPI,0x1000,self.spi_read,SPI,self.spi_write,SPI)
        self.u.hook_add(UC_HOOK_MEM_WRITE,self.check_dma_store,begin=self.syms['hy_dma_pcm'],end=self.syms['hy_dma_pcm']+2047)
    def check_dma_store(self,u,access,address,size,value,user):
        if not self.get(base.CCR)&1:return
        half=(address-self.syms['hy_dma_pcm'])//1024
        current=0 if self.get(base.CNDTR)>512 else 1
        assert half!=current,'DMA-active half overwritten during SPI'
        self.inactive_dma_stores+=1
    def progress(self,cycles):
        if not self.freeze_counter:self.cycles=(self.cycles+cycles)&0xffffffff
        self.sai_fraction+=cycles*88200
        words,self.sai_fraction=divmod(self.sai_fraction,79027200)
        self.advance(words,service=False)
    def dwt_read(self,u,offset,size,user):
        if offset!=4:return super().dwt_read(u,offset,size,user)
        assert size==4
        if self.dwt_ctrl&1:self.progress(64 if self.get(SPI)&64 or self.in_irq else 7903)
        return self.cycles
    def read(self,u,offset,size,bank):
        if bank+offset==base.GPIO+0x810:return 0 if self.inserted else 16
        return super().read(u,offset,size,bank)
    def write(self,u,offset,size,value,bank):
        address=bank+offset
        if address==base.GPIO+0x18:
            selected=self.selected
            if value&16:selected=False
            if value&(16<<16):selected=True
            if not selected:
                if self.sd_failure not in ['busy_stall','rx_stall','remove_payload','counter_stall_no_token']:
                    assert not self.busy_reads,'normal CS release before BSY clears'
                self.packet=[];self.response.clear();self.payload=False
            self.selected=selected
        super().write(u,offset,size,value,bank)
        if address==base.RCC+0x40 and value&0x1000:
            self.rx=None;self.busy_reads=0;self.regs[SPI]=0;self.regs[SPI+4]=0
    def spi_read(self,u,offset,size,bank):
        if offset==12:
            assert size==1,'DR must be read as byte'
            assert self.rx is not None
            value=self.rx;self.rx=None;return value
        assert size==4
        if offset==8:
            errors={'overrun':64,'mode_fault':32,'frame_error':256}
            if self.sd_failure in errors and self.get(SPI)&64:return 2|errors[self.sd_failure]
            if self.sd_failure=='tx_stall':return 0
            if self.sd_failure=='rx_stall' and self.rx is not None:return 2|128
            busy=self.busy_reads>0
            if self.busy_reads and self.sd_failure!='busy_stall':self.busy_reads-=1
            return 2|(513 if self.rx is not None else 0)|(128 if busy else 0)|(2048 if self.sd_failure=='tx_fifo_stall' and self.byte_count else 0)
        return self.get(SPI+offset)
    def spi_write(self,u,offset,size,value,bank):
        if offset==12:
            assert size==1 and self.get(SPI)&64 and self.rx is None
            assert self.get(SPI+4)==0x1700
            divisor=2<<((self.get(SPI)>>3)&7)
            self.progress(8*divisor);self.byte_count+=1
            self.rx=self.exchange(value&255);self.busy_reads=2
            if self.sd_failure=='remove_payload' and self.payload and self.byte_count%128==0:self.inserted=False
            return
        assert size==4;self.regs[SPI+offset]=value
        if offset==0 and value&64:
            assert value&0x307==0x304 and not value&0xc000
            hz=79027200//(2<<((value>>3)&7));self.rates.append(hz)
    def exchange(self,out):
        if not self.selected:
            assert out==255;self.high_clocks+=8;return 255
        value=self.response.popleft() if self.response else 255
        if self.packet or out&0xc0==0x40:
            self.packet.append(out)
            if len(self.packet)==6:self.respond();self.packet=[]
        return value
    def block(self,data,bad=False,missing=False):
        if missing:return
        self.response.extend([255,255,0xfe]);self.response.extend(data)
        crc=binascii.crc_hqx(data,0)^(1 if bad else 0)
        self.response.extend([crc>>8,crc&255])
    def respond(self):
        p=self.packet;command=p[0]&63;argument=int.from_bytes(bytes(p[1:5]),'big')
        assert p[5]==crc7(p[:5]),'bad command CRC'
        self.commands.append((command,argument));app=self.app;self.app=False
        if self.sd_failure=='no_response':return
        if command==0:
            assert self.high_clocks>=80 and self.rates[-1]<=400000
            self.idle=True;self.response.append(1)
        elif command==8:self.response.extend([1,0,0,1,170] if self.v2 else [5])
        elif command==58:
            ocr=0x00ff8000|(0 if self.idle else 0x80000000|(0x40000000 if self.hc else 0))
            self.response.append(int(self.idle));self.response.extend(ocr.to_bytes(4,'big'))
        elif command==55:self.app=True;self.response.append(int(self.idle))
        elif command==41:
            assert app and argument==(0x40000000 if self.v2 else 0)
            self.init_polls+=1
            if self.init_polls>=3:self.idle=False
            self.response.append(int(self.idle))
        elif command==16:assert not self.hc and argument==512;self.response.append(0)
        elif command==59:assert argument==1;self.crc_enabled=True;self.response.append(0)
        elif command==9:
            assert self.crc_enabled
            csd=bytearray(16);csd[3]=0x32;csd[5]=9
            if self.hc:csd[0]=0x40;csd[8]=63;csd[9]=255
            else:csd[7]=255;csd[8]=0xc0;csd[9]=3;csd[10]=0x80
            self.response.append(0);self.block(csd,bad=self.sd_failure=='csd_crc')
        elif command==17:
            assert self.crc_enabled and not self.idle
            lba=argument if self.hc else argument//512
            self.payload=True;self.response.append(0)
            if self.sd_failure=='data_token':self.response.append(9)
            else:self.block(bytes((lba+37*i)&255 for i in range(512)),bad=self.sd_failure=='data_crc',
                            missing=self.sd_failure in ['missing_token','counter_stall_no_token'])
            if self.sd_failure=='counter_stall_no_token':self.freeze_counter=True
        else:raise AssertionError(('unexpected/write command',command,argument))
    def successful(self):
        self.success();assert self.word(self.syms['hy_sd_result'])==0
        assert self.word(self.syms['hy_sd_actual_hz'])==9878400
        assert self.rates[:2]==[308700,308700] and self.rates[-1]==9878400
        assert bytes(self.u.mem_read(self.syms['hy_sd_sector'],512))==bytes((37*i)&255 for i in range(512))
        assert self.get(base.GPIO+0x14)&16 and not self.selected
        assert self.get(base.GPIO+0x20)&0xfff00000==0x55500000
        assert self.get(base.GPIO)&0xfc00==0xa800
    def failed(self):
        assert self.stopped[-1]=='hy_boot_halt' and self.word(self.syms['hy_sd_result'])!=0
        assert self.word(self.syms['hy_diagnostic']+8)==0 and self.state()[0]==3
        assert self.get(base.GPIO+0x414)&0x2001==0x2000
        assert self.get(base.GPIO+0x14)&16 and not self.selected
        assert not any(self.u.mem_read(self.syms['hy_sd_sector'],512))
    def read_lba(self,lba):
        self.u.reg_write(UC_ARM_REG_R0,self.syms['hy_sd_card']);self.u.reg_write(UC_ARM_REG_R1,lba)
        self.u.reg_write(UC_ARM_REG_R2,self.syms['hy_sd_sector'])
        self.u.reg_write(base.UC_ARM_REG_LR,self.return_pc|1)
        self.run(self.syms['sd_card_read']);assert self.stopped[-1]=='IRQ_return'
        return self.u.reg_read(UC_ARM_REG_R0)

if __name__=='__main__':
    cases=[]
    for v2,hc in [(False,False),(True,False),(True,True)]:
        m=Machine(v2=v2,hc=hc).boot();m.successful();assert m.read_lba(7)==0
        assert bytes(m.u.mem_read(m.syms['hy_sd_sector'],512))==bytes((7+37*i)&255 for i in range(512))
        assert m.commands[-1]==(17,7 if hc else 7*512)
        cases.append(dict(case='SDHC' if hc else 'SDSC_v2' if v2 else 'SDSC_v1',result='PASS',SPI_bytes=m.byte_count,rates=m.rates,commands=m.commands))
        print(cases[-1]['case'],'PASS',flush=True)
        if hc:
            count=len(m.commands);assert m.read_lba(16777216)==8 and len(m.commands)==count
            assert not any(m.u.mem_read(m.syms['hy_sd_sector'],512))
            assert m.read_lba(7)==0
            cases.append(dict(case='range_error_preserves_initialized_card',result='PASS'))
    for failure in ['absent','no_response','csd_crc','data_crc','data_token','missing_token','remove_payload',
                    'tx_stall','rx_stall','busy_stall','tx_fifo_stall','overrun','mode_fault','frame_error','counter_stall_no_token']:
        m=Machine(failure).boot();m.failed()
        cases.append(dict(case=failure,result='PASS',SD_result=m.word(m.syms['hy_sd_result']),SPI_error=m.word(m.syms['hy_sd_spi_error'])))
        print(failure,'PASS',flush=True)
        if failure=='data_crc':
            count=len(m.commands);assert m.read_lba(0)==5 and len(m.commands)==count
            cases.append(dict(case='read_fault_invalidates_card',result='PASS'))
    m=Machine().boot();m.successful()
    for lba in range(1,33):
        assert m.read_lba(lba)==0 and m.state()[0]==2
        assert bytes(m.u.mem_read(m.syms['hy_sd_sector'],512))==bytes((lba+37*i)&255 for i in range(512))
        m.u.reg_write(base.UC_ARM_REG_LR,m.return_pc|1);m.run(m.syms['hy_pcm_pump'])
        assert m.stopped[-1]=='IRQ_return'
    copied=m.word(m.syms['hy_pcm_blocks_copied']);assert copied>=2
    assert m.inactive_dma_stores>=2*512 and m.word(m.syms['hy_diagnostic']+8)==1
    cases.append(dict(case='32_sectors_with_PCM_refill',result='PASS',copied_halves=copied,inactive_DMA_stores=m.inactive_dma_stores))
    print('SPI and dynamic PCM together PASS',flush=True)
    paths=[Path(__file__),ROOT/'scripts/emulate_stm32_codec.py',ROOT/'scripts/emulate_stm32_stream.py',base.ELF,base.ELF.with_suffix('.bin')]
    report=dict(status='LINKED_ARM_SD_SPI_MODEL_PASS',cases=cases,full_player=False,hardware_executed=False,
      limits=['Ideal SPI/SD byte events and generated CSD/payload; not a real card model or timing guarantee',
              'DWT/SAI use nominal progress steps, no bus arbitration, electrical fronts or CPU WCET proof',
              'No FatFs/file/MP3/UI/resume; after sector diagnostic only muted PCM ramp',
              'SD maximum wait may exceed PCM queue duration; full playback buffering remains unqualified'],
      sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM SD cases PASS')
