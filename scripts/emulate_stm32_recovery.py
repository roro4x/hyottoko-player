"""Real ARM recovery code on inherited ideal SD/codec/FIFO models."""
from pathlib import Path
import importlib.util,json,hashlib,re,struct
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R3,UC_ARM_REG_LR
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'firmware/artifacts/stm32-wired-recovery'
spec=importlib.util.spec_from_file_location('controls_model',ROOT/'scripts/emulate_stm32_controls.py')
controls=importlib.util.module_from_spec(spec);spec.loader.exec_module(controls)
base=controls.base;play=controls.play;base.ELF=OUT/'hyottoko-stm32-recovery.elf'
play.addresses=sorted(int(m.group(1),16) for line in (OUT/'disassembly.txt').read_text().splitlines()
                     if (m:=re.match(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{4}\s+)+\s*[a-z]',line)))
class Machine(controls.Machine):
    def __init__(self,image):
        self.inject_lba=None;self.persistent_crc=False;self.faulted=False;self.pending_read=None;self.failed_read_bytes=[]
        super().__init__(image)
    def profile(self,u,address,size,user):
        super().profile(u,address,size,user)
        if self.in_irq:return
        if address==self.syms['f_read']&~1:
            self.pending_read=(u.reg_read(UC_ARM_REG_LR)&~1,u.reg_read(UC_ARM_REG_R3))
        elif self.pending_read and address==self.pending_read[0]:
            if u.reg_read(UC_ARM_REG_R0):self.failed_read_bytes.append(self.word(self.pending_read[1]))
            self.pending_read=None
    def respond(self):
        if self.packet[0]&63==17:
            lba=int.from_bytes(bytes(self.packet[1:5]),'big')
            if lba==self.inject_lba:
                self.commands.append((17,lba));self.response.append(0)
                self.block(self.image_bytes[lba*512:(lba+1)*512],bad=True)
                if not self.persistent_crc:self.inject_lba=None
                self.faulted=True;return
        return super().respond()
    def ready(self):
        self.until(lambda:self.value('hy_track_generation')>0 and self.value('hy_player_state') in (2,3))
        assert self.device[0,64]==0 and self.initial_word_stores==16384
        return self
    def until(self,predicate,limit=800):
        for _ in range(limit):
            if predicate():return
            self.tick(0)
        raise AssertionError(('transition timeout',self.value('hy_player_state'),self.value('hy_player_error')))
    def detach(self):
        self.inserted=False;self.foreground()
        self.until(lambda:self.value('hy_pcm_mode')==4 and self.device[0,64]==12)
        assert self.value('hy_player_state')==9 and self.state()[0]==2
    def swap(self,image):
        self.image=image;self.image_bytes=(ROOT/image['path']).read_bytes()
    def complete(self):
        count=self.value('hy_tracks_completed')
        self.wait(lambda:self.value('hy_tracks_completed')==count+1,1800)
    def compare(self,generation,image):
        raw=(play.OUT/(image['fixture']+'.expected.pcm')).read_bytes()
        expected=struct.unpack('<'+'h'*(len(raw)//2),raw);actual=self.music[generation]
        assert len(actual)==len(expected),(len(actual),len(expected))
        maximum=max(abs(a-b) for a,b in zip(actual,expected));assert maximum<=1,maximum
        return dict(PCM_words=len(actual),max_abs_error=maximum)

if __name__=='__main__':
    paths=[Path(__file__),base.ELF,base.ELF.with_suffix('.bin'),OUT/'build-report.json',
           ROOT/'scripts/emulate_stm32_controls.py',
           *(ROOT/'scripts'/('emulate_stm32_'+name+'.py') for name in ['playback','fatfs','sd','codec','stream']),
           ROOT/'firmware/artifacts/stm32-playback-images/manifest.json']
    paths+=[ROOT/p for p in json.loads((OUT/'build-report.json').read_text())['sha256']]
    for image in [play.images[0],play.images[1],play.images[-1]]:
        paths += [ROOT/image['path'],play.OUT/(image['fixture']+'.expected.pcm')]
    paths=list(dict.fromkeys(paths));inputs={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    cases=[]
    m=Machine(play.images[0]);m.inserted=False;m.boot()
    assert m.stopped[-1]=='hy_boot_idle' and m.value('hy_player_state')==9 and m.device[0,64]==12
    for _ in range(300):m.tick(0)
    assert not m.commands and m.value('hy_track_generation')==0
    m.inserted=True
    for _ in range(30):m.tick(0)
    m.inserted=False
    for _ in range(30):m.tick(0)
    assert not m.commands
    m.inserted=True;m.ready()
    for _ in range(3):m.half()
    m.detach();q=m.syms['hy_pcm'];queue=bytes(m.u.mem_read(q,65672))
    audio=bytes(m.u.mem_read(m.syms['hy_audio'],29296))
    for _ in range(100):m.tick(0)
    assert queue==bytes(m.u.mem_read(q,65672)) and audio==bytes(m.u.mem_read(m.syms['hy_audio'],29296))
    m.inserted=True;m.until(lambda:m.value('hy_media_restored')==1)
    assert m.value('hy_track_generation')==1
    m.complete();comparison=m.compare(1,play.images[0])
    cases.append(dict(case='boot_without_card_bounce_remove_restore_exact_PCM',result='PASS',**comparison))
    print('Absent boot, insertion debounce, removal/restore PCM PASS',flush=True)
    m=Machine(play.images[0]).boot().ready();m.command(1);m.wait(lambda:m.value('hy_player_state')==7)
    m.command(2);m.wait(lambda:m.value('hy_track_generation')==2)
    path=bytes(m.u.mem_read(m.syms['hy_player_path'],1024));assert len(path.split(b'\0')[0])>700
    m.detach();m.inserted=True;m.until(lambda:m.value('hy_media_restored')==1)
    assert m.value('hy_player_state')==7 and m.value('hy_user_paused')==1 and m.device[0,64]==12
    assert bytes(m.u.mem_read(m.syms['hy_player_path'],1024))==path and m.value('hy_track_generation')==2
    cases.append(dict(case='paused_LFN255_selection_preserved_across_remount',result='PASS'))
    print('Paused LFN255 remount PASS',flush=True)
    m.detach();m.swap(play.images[1]);m.inserted=True
    m.until(lambda:m.value('hy_track_generation')==3)
    assert m.value('hy_media_restored')==1 and m.value('hy_user_paused')==1 and m.device[0,64]==12
    m.command(1);m.complete();comparison=m.compare(3,play.images[1])
    cases.append(dict(case='changed_file_restarts_preserves_pause_no_stale_PCM',result='PASS',**comparison))
    print('Changed file restart and fresh PCM PASS',flush=True)
    m=Machine(play.images[0]).boot().ready();m.command(1);m.wait(lambda:m.value('hy_player_state')==7);m.detach()
    image=bytearray(m.image_bytes);image[510:512]=b'\0\0';m.image_bytes=bytes(image);m.inserted=True
    m.until(lambda:m.value('hy_player_state')==10)
    commands=len(m.commands)
    for _ in range(400):m.tick(0)
    assert len(m.commands)==commands and m.state()[0]==2 and m.device[0,64]==12
    m.swap(play.images[0]);m.command(1);m.until(lambda:m.value('hy_media_restored')==1)
    assert m.value('hy_user_paused')==1 and m.value('hy_track_generation')==1
    cases.append(dict(case='bad_mount_latches_media_error_PLAY_retries_without_reset',result='PASS'))
    print('Bad mount remains muted, explicit retry PASS',flush=True)
    m=Machine(play.images[-1]).boot().ready()
    assert bytes(m.u.mem_read(m.syms['hy_player_path'],64)).startswith(b'/ALBUM/Deep song.mp3\0')
    m.inject_lba=m.image['data_lba']+m.image['file_clusters'][3][40]-2
    m.persistent_crc=True
    for _ in range(1500):
        if m.faulted:break
        m.half()
    assert m.faulted and m.value('hy_player_state')==9
    assert any(n>0 for n in m.failed_read_bytes),m.failed_read_bytes
    m.until(lambda:m.value('hy_media_restored')==1)
    m.until(lambda:m.value('hy_player_state')==10)
    assert len(m.failed_read_bytes)==2 and all(n>0 for n in m.failed_read_bytes),m.failed_read_bytes
    commands=len(m.commands)
    for _ in range(400):m.tick(0)
    assert len(m.commands)==commands and m.device[0,64]==12
    m.inject_lba=None;m.command(1);m.until(lambda:m.value('hy_media_restored')==2)
    assert m.value('hy_track_generation')==1
    m.complete();comparison=m.compare(1,play.images[-1])
    cases.append(dict(case='partial_CRC_read_one_auto_retry_then_latch_PLAY_recovery_exact_PCM',result='PASS',**comparison,
                      failed_read_bytes=m.failed_read_bytes,observed_stack_bytes=0x20040000-m.min_sp,inactive_DMA_stores=m.inactive_dma_stores))
    print('Partial CRC reads, bounded auto retry, PLAY recovery and full long PCM PASS',flush=True)
    m=Machine(play.images[-1]).boot().ready();m.command(1);m.wait(lambda:m.value('hy_player_state')==7)
    m.detach();m.swap(play.images[0]);m.inserted=True;m.until(lambda:m.value('hy_track_generation')==2)
    assert m.value('hy_media_restored')==0 and m.value('hy_player_state')==7
    cases.append(dict(case='smaller_replacement_than_old_read_offset_starts_fresh',result='PASS'))
    m.invoke('hy_player_command',4) # do not service the pending NEXT before removal
    m.detach();m.inserted=True;m.until(lambda:m.value('hy_track_generation')==3)
    assert m.value('hy_selected_index')==1 and m.value('hy_player_state')==7
    cases.append(dict(case='NEXT_selection_committed_before_removal',result='PASS'))
    print('Smaller replacement and pending NEXT/removal PASS',flush=True)
    assert inputs=={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'inputs changed'
    report=dict(status='LINKED_ARM_RECOVERY_MODEL_PASS',cases=cases,hardware_executed=False,full_player=False,
      limits=['Ideal inherited peripherals; optimistic instruction timing, manually dispatched SysTick; no physical WCET proof',
              'Runtime RAM recovery only; no persistent checkpoint across reset/power loss',
              'File identity uses path,size,first512/last512 CRC32; middle-only edits and CRC collisions may evade detection',
              'GPIO card detect polled in foreground/producer; unobserved rapid card swap is not guaranteed detected',
              'Volume/mute register state and digital PCM checked; analog audio/power/electrical contact bounce not modeled'],sha256=inputs)
    (OUT/'emulation-report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(cases),'ARM recovery scenarios PASS',flush=True)
