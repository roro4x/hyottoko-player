"""Execute the linked Cortex-M4 image. MMIO status is an explicit ideal model.

This is CPU execution, not a transistor/peripheral implementation of STM32L496.
"""
from pathlib import Path
import json,struct,hashlib,io
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE,UC_HOOK_MEM_INVALID
from unicorn.arm_const import UC_CPU_ARM_CORTEX_M4,UC_ARM_REG_MSP,UC_ARM_REG_SP,UC_ARM_REG_XPSR,UC_ARM_REG_PC,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_LR
from elftools.elf.elffile import ELFFile

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-boot'
ELF=OUT/'hyottoko-stm32-boot.elf'
RCC=0x40021000;CR=RCC;CFGR=RCC+8;PLLCFGR=RCC+12;CCIPR=RCC+0x88
PWR=0x40007000;FLASH=0x40022000;GPIO=0x48000000

def execute(fault=0,delayed_ready=False,exception=None):
    data=ELF.read_bytes();elf=ELFFile(io.BytesIO(data))
    symbols={s.name:s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
    uc=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS);uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
    peripheral_ranges=[(RCC,0x1000),(PWR,0x1000),(FLASH,0x1000),(GPIO,0x1000)]
    regs={}
    def peripheral(address):return any(base<=address<base+size for base,size in peripheral_ranges)
    for address,size in [(0x08000000,0x80000),(0x20000000,0x40000),(0x10000000,0x10000),(0xe000e000,0x2000)]:
        uc.mem_map(address,size)
    uc.mem_write(0x20000000,b'\xa5'*0x40000)
    for segment in elf.iter_segments():
        if segment['p_type']=='PT_LOAD':uc.mem_write(segment['p_paddr'],segment.data())
    def get(address):
        return regs.get(address,0) if peripheral(address) else struct.unpack('<I',bytes(uc.mem_read(address,4)))[0]
    def put(address,value):
        if peripheral(address):regs[address]=value&0xffffffff
        else:uc.mem_write(address,struct.pack('<I',value&0xffffffff))
    put(CR,0x63);put(CFGR,0);put(CCIPR,0xa0000000)
    for base,value in [(GPIO,0xabffffff),(GPIO+0x400,0xfffffebf),(GPIO+0x800,0xffffffff)]:put(base,value)
    events=[];reads={};counts={'hse':0,'pll':0}
    stopped=[]
    def status(address):
        value=regs.get(address,get(address))
        if address==CR:
            value&=~(2|0x20000|0x2000000)
            if value&1 and fault!=2:value|=2
            if value&0x10000:
                counts['hse']+=1
                if fault!=8 and (not delayed_ready or counts['hse']>=16):value|=0x20000
            if fault==7:value|=0x20000
            if value&0x1000000:
                counts['pll']+=1
                if fault!=9 and (not delayed_ready or counts['pll']>=16):value|=0x2000000
            if fault==6:value|=0x2000000
        elif address==CFGR:
            value&=~12
            if fault==3:value|=4
            elif value&3==3 and fault!=10:value|=12
        elif address==PWR+0x14:value=0x400 if fault==4 else 0
        elif address==FLASH and fault==5:value=0
        regs[address]=value
    def read_hook(u,access,address,size,value,user):
        if address in [CR,CFGR,PLLCFGR,CCIPR,PWR+0x14,FLASH]:
            reads[address]=reads.get(address,0)+1;status(address)
    def write_hook(u,access,address,size,value,user):
        if address in [CR,CFGR,PLLCFGR,CCIPR]:
            prior=regs.get(address,0)
            if address==PLLCFGR:
                assert not (regs[CR]&(0x1000000|0x2000000))
                assert value==16849971
            if address==CR and (prior^value)&0x40000:
                assert not prior&(0x10000|0x20000),'bypass changed with active HSE'
            if address==CFGR and value&3==3:
                assert regs[CR]&0x2000000,'switch without lock'
                assert get(FLASH)&7==4,'clock raised without flash latency'
                assert get(PWR)&0x600==0x200,'clock raised outside Range1'
            if address==CR:
                if not prior&0x10000 and value&0x10000:counts['hse']=0
                if not prior&0x1000000 and value&0x1000000:counts['pll']=0
            regs[address]=value
            events.append(dict(address=hex(address),value=hex(value)))
        if GPIO<=address<GPIO+0xc00:
            base=GPIO+((address-GPIO)//0x400)*0x400;offset=address-base
            assert get(RCC+0x4c)&(1<<((base-GPIO)//0x400)),'GPIO clock not enabled'
            if offset==0x18: # BSRR writes update ODR atomically in the model.
                current=get(base+0x14);new=(current|(value&0xffff))&~(value>>16)
                if fault==1 and base==GPIO+0x400:new&=~(1<<13)
                put(base+0x14,new)
            if offset==0 and base==GPIO+0x400 and fault!=1:
                assert get(base+0x14)&(1<<13),'inhibit latch not set before MODER'
                assert not get(base+0x14)&1,'codec reset released during boot'
            events.append(dict(address=hex(address),value=hex(value)))
    def stop(u,address,size,user):stopped.append(user);u.emu_stop()
    def mmio_read(u,offset,size,base):
        assert size==4
        address=base+offset;read_hook(u,0,address,size,0,None)
        return get(address)
    def mmio_write(u,offset,size,value,base):
        assert size==4
        address=base+offset;write_hook(u,0,address,size,value,None)
        # Read-only status fields are rebuilt by the read accessor.
        regs[address]=value
    for address,size in peripheral_ranges:
        uc.mmio_map(address,size,mmio_read,address,mmio_write,address)
    for name in ['hy_boot_idle','hy_boot_halt']:
        pc=symbols[name]&~1;uc.hook_add(UC_HOOK_CODE,stop,name,pc,pc)
    sp=get(0x08000000);reset=get(0x08000004)
    assert sp==0x20040000 and reset==symbols['Reset_Handler']
    assert get(0x0800003c)==symbols['SysTick_Handler']
    for index,name in [(2,'NMI_Handler'),(3,'HardFault_Handler'),(4,'MemManage_Handler'),
                       (5,'BusFault_Handler'),(6,'UsageFault_Handler')]:
        assert get(0x08000000+index*4)==symbols[name],('vector',name)
    uc.reg_write(UC_ARM_REG_MSP,sp);uc.reg_write(UC_ARM_REG_SP,sp);uc.reg_write(UC_ARM_REG_XPSR,0x1000000)
    def invalid(u,access,address,size,value,user):
        print('unmapped access',hex(address),'size',size,'PC',hex(u.reg_read(UC_ARM_REG_PC)),
              'R0',hex(u.reg_read(UC_ARM_REG_R0)),'R1',hex(u.reg_read(UC_ARM_REG_R1)),
              'LR',hex(u.reg_read(UC_ARM_REG_LR)),'SP',hex(u.reg_read(UC_ARM_REG_SP)),flush=True)
        return False
    uc.hook_add(UC_HOOK_MEM_INVALID,invalid)
    uc.emu_start(reset,0,count=12000000)
    assert stopped,'image did not reach a bounded stop'
    def diagnostic():return struct.unpack('<5I',bytes(uc.mem_read(symbols['hy_diagnostic'],20)))
    cookie,result,ready,sysclk,exc=diagnostic()
    assert cookie==0x48594f54,'.data copy failed'
    assert get(symbols['hy_ticks'])==0,'.bss clear failed'
    assert result==fault,(fault,result)
    assert stopped[-1]==('hy_boot_halt' if fault else 'hy_boot_idle')
    assert ready==int(fault==0)
    assert not get(GPIO+0x414)&1,'codec reset should remain LOW'
    if fault!=1:assert get(GPIO+0x414)&(1<<13),'inhibit should remain HIGH'
    assert get(GPIO+0x14)&16,'SD CS should remain inactive'
    assert get(0xe000ed08)==0x08000000,'VTOR not relocated'
    assert get(0xe000ed88)&0xf00000==0xf00000,'FPU CPACR not enabled'
    if not fault:
        assert sysclk==79027200 and get(symbols['SystemCoreClock'])==79027200
        assert get(CCIPR)==0xa0800000,'unrelated clock selections changed'
        assert get(0xe000e014)==79026,'unexpected SysTick reload'
        # SWD pins PA13/PA14 must retain reset modes.
        assert get(GPIO)&(15<<26)==0xabffffff&(15<<26)
    if exception:
        assert not fault
        # Directly execute the genuine handler body; this does not emulate
        # NVIC exception entry, CSS hardware failure, or exception stacking.
        put(GPIO+0x414,1);stopped.clear()
        uc.emu_start(symbols[exception],0,count=100000)
        assert stopped[-1]=='hy_boot_halt'
        assert get(GPIO+0x414)&(1<<13) and not get(GPIO+0x414)&1
        assert diagnostic()[2]==0 and diagnostic()[4]=={'NMI_Handler':1,'HardFault_Handler':2}[exception]
    return dict(fault=fault,delayed_ready=delayed_ready,direct_handler=exception,
                result='PASS',stop=stopped[-1],register_reads=sum(reads.values()),events=events)

if __name__=='__main__':
    cases=[]
    for fault in range(11):
        cases.append(execute(fault));print('ARM case',fault,'PASS',flush=True)
    cases.append(execute(delayed_ready=True));print('delayed flags PASS',flush=True)
    for handler in ['NMI_Handler','HardFault_Handler']:
        cases.append(execute(exception=handler));print('handler',handler,'PASS',flush=True)
    report=dict(status='LINKED_ARM_BOOT_EMULATION_PASS',cpu='Cortex-M4/Unicorn2.1.4',cases=cases,
                image_sha256=hashlib.sha256(ELF.with_suffix('.bin').read_bytes()).hexdigest(),
                hardware_executed=False,full_player=False,
                limits=['RCC/PWR/FLASH/GPIO are ideal MMIO models; analog clocks, timing and power are not simulated',
                        'SysTick configuration checked; interrupt timing and WFI scheduling not exercised',
                        'Exception handler bodies called directly; no NVIC entry/stacking/CSS-failure emulation',
                        'GPIO write-failure case detects inability to assert inhibit; cannot repair a failed physical output',
                        'No SAI/DMA, codec, card, MP3, filesystem or audio real-time proof'],
                sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ELF,ELF.with_suffix('.bin')]})
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Linked ARM image:14 cases PASS')
