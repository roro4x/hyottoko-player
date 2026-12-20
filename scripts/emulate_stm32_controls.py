"""Execute controls ARM ELF using inherited ideal SD/codec/DMA models.
No NVIC entry, bus arbitration, analog sound, or physical WCET proof.
"""
from pathlib import Path
from collections import deque, defaultdict
import importlib.util, json, struct, re, hashlib
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'firmware/artifacts/stm32-wired-controls'
spec=importlib.util.spec_from_file_location('playback_model',ROOT/'scripts/emulate_stm32_playback.py')
play=importlib.util.module_from_spec(spec);spec.loader.exec_module(play)
base=play.base;base.ELF=OUT/'hyottoko-stm32-controls.elf'
play.addresses=sorted(int(m.group(1),16) for line in (OUT/'disassembly.txt').read_text().splitlines()
                     if (m:=re.match(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{4}\s+)+\s*[a-z]',line)))

class TaggedFIFO(deque):
    def __init__(self,owner):super().__init__();self.owner=owner;self.tags=deque()
    def append(self,value):
        m=self.owner;generation,valid=m.half_tags[m.cursor//512]
        self.tags.append(generation if m.cursor%512<valid*2 else 0)
        super().append(value)
    def popleft(self):
        self.owner.last_tag=self.tags.popleft();return super().popleft()
    def clear(self):super().clear();self.tags.clear()

class TaggedOutput(list):
    def __init__(self,owner):super().__init__();self.owner=owner
    def append(self,value):
        super().append(value);m=self.owner
        if m.last_tag:m.music[m.last_tag].append(value)

class Machine(play.Machine):
    def __init__(self,image):
        self.pressed=0;self.half_tags=[(0,0),(0,0)];self.last_tag=0;self.music=defaultdict(list)
        self.initialized=set();self.initial_word_stores=0
        super().__init__(image)
        self.fifo=TaggedFIFO(self);self.output=TaggedOutput(self)
        self.u.mem_write(0x10000000,b'\xa5'*65536)
        self.u.hook_add(UC_HOOK_MEM_WRITE,self.sram_write,begin=0x10000000,end=0x1000ffff)
        self.u.hook_add(UC_HOOK_MEM_READ,self.sram_read,begin=0x10000000,end=0x1000ffff)
    def sram_write(self,u,access,address,size,value,user):
        word=address&~3
        if word not in self.initialized:
            assert size==4 and address==word and value==0,'SRAM2 first access must initialize parity word'
            self.initialized.add(word);self.initial_word_stores+=1
    def sram_read(self,u,access,address,size,value,user):
        assert all(p in self.initialized for p in range(address&~3,(address+size+3)&~3,4))
    def read(self,u,offset,size,bank):
        if bank+offset==base.GPIO+0x810:return (31<<6)&~(self.pressed<<6)|(0 if self.inserted else 16)
        return super().read(u,offset,size,bank)
    def value(self,name):return self.word(self.syms[name])
    def check_dma_store(self,u,access,address,size,value,user):
        super().check_dma_store(u,access,address,size,value,user)
        if not self.get(base.CCR)&1:return
        offset=address-self.syms['hy_dma_pcm']
        if offset%1024==0:
            tag=(0,0)
            if self.value('hy_pcm_mode')==1:
                q=self.syms['hy_pcm'];r=self.word(q+65668);w=self.word(q+65664)
                if r!=w:
                    frames=struct.unpack('<H',self.u.mem_read(q+65536+2*(r%64),2))[0]
                    tag=(self.value('hy_track_generation'),frames)
            self.half_tags[offset//1024]=tag
    def invoke(self,name,arg=None):
        if arg is not None:self.u.reg_write(UC_ARM_REG_R0,arg)
        return super().invoke(name)
    def foreground(self):
        self.invoke('hy_ui_poll');self.invoke('hy_player_service')
        assert self.value('hy_player_state')!=5,(self.value('hy_player_error'),self.state())
        assert bytes(self.u.mem_read(0x20038000-32,32))==b'\xa5'*32,'32KiB stack reserve guard'
    def half(self):
        n=self.get(base.CNDTR);self.advance(n if n<=512 else n-512);self.foreground()
    def tick(self,pressed,service=True):
        self.pressed=pressed;self.progress(79027);self.service();self.call('SysTick_Handler')
        if service:self.foreground()
    def key(self,mask):
        for _ in range(35):self.tick(mask)
        for _ in range(35):self.tick(0)
    def command(self,mask):self.invoke('hy_player_command',mask);self.foreground()
    def wait(self,predicate,limit=300):
        for _ in range(limit):
            if predicate():return
            self.half()
        raise AssertionError('control transition timeout')
    def ready(self):
        assert self.stopped[-1]=='hy_boot_idle' and self.value('hy_player_state') in (2,3)
        assert self.initial_word_stores==16384
        assert self.value('hy_track_generation')==1
        assert self.word(self.syms['hy_list']+512)==4
        assert self.get(base.GPIO+0x800)&(0x3ff<<12)==0
        assert self.get(base.GPIO+0x80c)&(0x3ff<<12)==0
        assert self.device[0,64]==0 and self.value('hy_volume_half_db')==0xffffffc4
        return self

if __name__=='__main__':
    paths=[Path(__file__),base.ELF,base.ELF.with_suffix('.bin'),OUT/'build-report.json',
           *(ROOT/'scripts'/('emulate_stm32_'+name+'.py') for name in ['playback','fatfs','sd','codec','stream']),
           ROOT/'firmware/artifacts/stm32-playback-images/manifest.json',
           ROOT/play.images[-1]['path'],play.OUT/(play.images[-1]['fixture']+'.expected.pcm')]
    paths+= [ROOT/p for p in json.loads((OUT/'build-report.json').read_text())['sha256']]
    paths=list(dict.fromkeys(paths))
    inputs={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    cases=[]
    m=Machine(play.images[-1]).boot().ready()
    for _ in range(8):m.half()
    m.key(1);m.wait(lambda:m.value('hy_player_state')==7)
    q=m.syms['hy_pcm'];queued=bytes(m.u.mem_read(q,65672));a=bytes(m.u.mem_read(m.syms['hy_audio'],29296))
    for _ in range(12):m.half()
    assert bytes(m.u.mem_read(q,65672))==queued and bytes(m.u.mem_read(m.syms['hy_audio'],29296))==a
    assert m.device[0,64]==12 and not any(m.output[-1024:])
    m.key(1);m.wait(lambda:m.value('hy_tracks_completed')==1,1500)
    raw=(play.OUT/(play.images[-1]['fixture']+'.expected.pcm')).read_bytes()
    expected=struct.unpack('<'+'h'*(len(raw)//2),raw);actual=m.music[1]
    assert len(actual)==len(expected),(len(actual),len(expected))
    maximum=max(abs(a-b) for a,b in zip(actual,expected));assert maximum<=1,maximum
    cases.append(dict(case='GPIO_play_pause_resume_exact_PCM',result='PASS',PCM_words=len(actual),max_abs_error=maximum,
                      SRAM2_initialized_words=m.initial_word_stores,inactive_DMA_stores=m.inactive_dma_stores,
                      observed_stack_bytes=0x20040000-m.min_sp))
    print('GPIO pause/resume, retained decoder/queue, full long PCM PASS',flush=True)
    # A fresh image isolates deliberate skips from the continuity test.
    m=Machine(play.images[-1]).boot().ready();m.command(1);m.wait(lambda:m.value('hy_player_state')==7)
    m.key(2);m.wait(lambda:m.value('hy_track_generation')==2)
    assert m.value('hy_selected_index')==3 and m.value('hy_player_state')==7
    m.key(4);m.wait(lambda:m.value('hy_track_generation')==3)
    assert m.value('hy_selected_index')==0 and m.value('hy_player_state')==7 and m.device[0,64]==12
    for _ in range(70):m.command(8)
    assert m.value('hy_volume_half_db')==0 and m.device[0,65]==0
    for _ in range(70):m.command(16)
    assert m.value('hy_volume_half_db')==0xffffff81 and m.device[0,65]==129
    m.command(1);assert m.value('hy_user_paused')==0 and m.device[0,64]==12
    m.command(8);assert m.device[0,64]==0
    cases.append(dict(case='paused_prev_next_wrap_volume_mute',result='PASS'))
    print('paused track wrap, volume clamps/mute PASS',flush=True)
    # True debounced GPIO overflow: producer keeps running but foreground is withheld.
    m.command(1);m.wait(lambda:m.value('hy_player_state')==7)
    for _ in range(18):
        for _ in range(35):m.tick(8,False)
        for _ in range(35):m.tick(0,False)
    assert m.value('hy_ui_overruns')==2
    m.foreground();assert m.value('hy_user_paused')==1
    m.key(1);assert m.value('hy_user_paused')==0
    cases.append(dict(case='GPIO_queue_overflow_forces_pause_fresh_PLAY_resumes',result='PASS'))
    print('GPIO overflow fail-safe and fresh PLAY PASS',flush=True)
    assert inputs=={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'inputs changed during execution'
    report=dict(status='LINKED_ARM_CONTROLS_MODEL_PASS',cases=cases,hardware_executed=False,full_player=False,
      limits=['Inherited ideal SPI/SD/codec/FIFO models; CPU instruction timing optimistic, no WCET proof',
              'SysTick body called manually at nominal intervals; no NVIC entry/stacking model',
              'PCM tags track actual DMA reads/FIFO output; volume/mute checked as register state only',
              'SRAM2 first word writes checked in ARM code; physical parity circuitry not simulated',
              'Resume across power loss, removal/remount, battery, power and full PCB/CAD remain open'],
      sha256=inputs)
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM control cases PASS',flush=True)
