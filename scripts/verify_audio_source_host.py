"""Run the real SD producer/decoder with host-only mount and task/queue shims.
This is deliberately not an IDF, SD electrical, radio or timing test.
"""
from pathlib import Path
import subprocess,tempfile,shutil,json,hashlib
r=Path(__file__).resolve().parents[1];main=r/'firmware/bluetooth/main';stubs=r/'firmware/tests/audio_source_host_stubs'
paths=[main/name for name in ['audio_source.c','audio_source.h','playlist.c','playlist.h','bt_pcm.c','bt_pcm.h','audio_output.c','audio_output.h','sample_rate.c','sample_rate.h','sample_rate_coeffs.h','playback_resume.c','playback_resume.h','pairing_tone.c','pairing_tone.h']]
paths += [r/'firmware/tests/audio_source_host_test.c',r/'firmware/third_party/minimp3/minimp3.h']+list(stubs.rglob('*.h'))
paths += [r/'firmware/fixtures'/n for n in ['stereo44100_128.mp3','stereo48000_320.mp3','stereo32000_192.mp3','mono22050_64.mp3']]
paths += [Path(__file__)]
source_hashes={str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
case_results=[]
with tempfile.TemporaryDirectory(prefix='hyottoko-source-') as d:
 root=Path(d);music=root/'music';music.mkdir()
 for target,fixture in [('A.mp3','stereo44100_128.mp3'),('B.mp3','stereo48000_320.mp3')]:
  shutil.copyfile(r/'firmware/fixtures'/fixture,music/target)
 (music/'C.mp3').write_bytes(b'Not a valid MP3 frame\x00\x00')
 flags=['clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
 '-fno-omit-frame-pointer','-pthread','-I'+str(stubs),'-I'+str(main),'-I'+str(r/'firmware/third_party/minimp3')]
 cases=[('convert48000',music,'stereo48000_320.mp3'),('convert32000',music,'stereo32000_192.mp3'),('convert22050',music,'mono22050_64.mp3'),('fatal',root/'missing',None),('recovery',music,'stereo48000_320.mp3'),('unmount_fault',music,'stereo48000_320.mp3'),('bus_fault',music,'stereo48000_320.mp3')]
 cases += [(mode,music,'stereo44100_128.mp3') for mode in ['resume_capture','resume_boot','resume_restart','resume_mismatch','resume_missing','resume_invalid']]
 cases += [(mode+'_'+suffix,music,fixture) for suffix,fixture in [('rate48','stereo48000_320.mp3'),('rate22','mono22050_64.mp3')] for mode in ['resume_capture','resume_boot']]
 cases += [(mode,music,'stereo44100_128.mp3') for mode in ['selection_capture_offline','selection_boot','selection_capture_paused','selection_boot']]
 cases += [(mode,music,'stereo48000_320.mp3') for mode in ['media_resume','media_mismatch','media_missing']]
 for scenario,directory,fixture in cases:
  shutil.copyfile(r/'firmware/fixtures/stereo44100_128.mp3',music/'A.mp3')
  (music/'C.mp3').write_bytes(b'Not a valid MP3 frame\x00\x00')
  if fixture:
   data=(r/'firmware/fixtures'/fixture).read_bytes()
   (music/'B.mp3').write_bytes(data*(20 if scenario.startswith(('resume_','media_')) else 1))
  obj=root/(scenario+'.o');exe=root/scenario
  subprocess.run(flags+['-DCONFIG_HYOTTOKO_MUSIC_ROOT='+json.dumps(str(directory)),'-Dfopen=host_fopen','-Dfread=host_fread','-Dferror=host_ferror','-Dfclose=host_fclose','-Dfseek=host_fseek','-c',str(main/'audio_source.c'),'-o',str(obj)],check=True)
  subprocess.run(flags+[str(obj),str(main/'playlist.c'),str(main/'bt_pcm.c'),str(main/'audio_output.c'),str(main/'pairing_tone.c'),str(main/'sample_rate.c'),str(main/'playback_resume.c'),str(r/'firmware/tests/audio_source_host_test.c'),'-lm','-o',str(exe)],check=True)
  mode=scenario if scenario in ['fatal','recovery','unmount_fault','bus_fault'] or scenario.startswith(('resume_','selection_','media_')) else 'normal'
  if mode.endswith(('_rate48','_rate22')):mode=mode.rsplit('_',1)[0]
  res=subprocess.run([str(exe),mode,'mono' if fixture and fixture.startswith('mono') else 'stereo',str(directory)],capture_output=True,text=True,timeout=40)
  if res.returncode:raise RuntimeError(res.stdout+res.stderr)
  case_results.append({'scenario':scenario,'mode':mode,'return_code':res.returncode,'output':res.stdout.strip()})
  print(scenario+': '+res.stdout.strip())
assert source_hashes=={str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)},'Source changed during checks; report not refreshed'
report={'status':'PASS','scope':'Actual producer, minimp3, playlist and PCM renderer on host ASan/UBSan with fake SD mount and pthread task/queue shim; not IDF, SD hardware, radio, stack or realtime proof',
 'checks':['Ring-full NEXT while callback offline waits for discard acknowledgement','Paused track change and resume-capable producer',
 'PREV/NEXT wrap and decoder/resampler reset','Actual stereo 48/32kHz and mono22.05kHz MP3 conversion; ring contains nonzero PCM with expected channel relationship','Corrupt-track explicit recovery','Natural EOF advances after resampler tail and ring drain',
 'No automatic busy-loop over corrupt tracks','Missing library waits for retry with commands disabled; mount config never formats',
 'Removal with full/offline PCM ring closes file before unmount and SPI free without waiting for callback',
 'Failed mount releases owned bus before retry; insertion rescans changed library',
 'A real PREV/NEXT API call preempted across media generations cannot select a new-card track',
 'Read error and fopen EIO with asserted card-detect remount; repeated reinsertion works',
 'Unmount/SPI-free errors latch source fault; no stale pointer reuse or new mount',
 'Actual consumed-PCM checkpoint serialized and cold-loaded by another process for 44.1/48kHz stereo and 22.05kHz mono; saved B selected and MP3 offset sought with decoder reset/nonzero output',
 'Automatic track prefill alone never publishes a resume point; changed sampled file identity, missing path and invalid nonterminated API checkpoint never apply stale seek',
 'Explicit decodable selection checkpoints zero offset without a callback; no PCM publication until consumer flush ack',
 'Selected-but-unconsumed B survives serialization/cold boot in offline and paused scenarios',
 'Corrupt explicit C preserves B checkpoint; removal of prepared file closes before unmount even while no callback',
 'Live remount uses consumed B checkpoint after full-ring offline removal; matching sampled identity seeks, changed identity restarts B, missing B selects A; renderer flush fence and nonzero PCM verified'],
 'case_count':len(case_results),'cases':case_results,'source_sha256':source_hashes}
(r/'firmware/reports/audio-source-host-check.json').write_text(json.dumps(report,indent=2)+'\n')
