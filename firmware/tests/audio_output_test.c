/* SPDX-License-Identifier: BSD-3-Clause */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "audio_output.h"
static bt_pcm_ring q;static audio_output o;
static int16_t samples[2048*2];static uint8_t bytes[2048*4+1];
static int value(unsigned i){return i%4==0?-32768:i%4==1?32767:i%4==2?-12345:4321;}
static int read_sample(const uint8_t *p){unsigned v=p[0]|(unsigned)p[1]<<8;return v>32767?(int)v-65536:(int)v;}
static void check(unsigned input_frame,unsigned frames,uint32_t gain,uint32_t target){
 for(unsigned i=0;i<frames;i++){
  if(gain<target)gain+=(target-gain<128?target-gain:128);
  else if(gain>target)gain-=(gain-target<128?gain-target:128);
  for(unsigned c=0;c<2;c++){
   int64_t v=value((input_frame+i)*2+c);
   assert(read_sample(bytes+i*4+c*2)==v*(int64_t)gain/32768);
  }
 }
 assert(o.current_gain==gain);
}
int main(void){
 for(unsigned i=0;i<4096;i++)samples[i]=(int16_t)value(i);
 bt_pcm_init(&q);audio_output_init(&o,&q);
 assert(bt_pcm_push(&q,samples,2048,2)==2048);
 memset(bytes,0xaa,sizeof(bytes));assert(audio_output_render(&o,bytes,100)==0);
 for(unsigned i=0;i<400;i++)assert(bytes[i]==0);assert(bytes[400]==0xaa);assert(atomic_load(&q.read)==0);
 audio_output_online(&o,true);assert(audio_output_render(&o,bytes,64)==0);check(0,64,0,4096);
 assert(atomic_load(&q.read)==64);
 audio_output_volume(&o,99);assert(audio_output_render(&o,bytes,300)==0);check(64,300,4096,32767);
 audio_output_pause(&o,true);memset(bytes,0xaa,sizeof(bytes));
 assert(audio_output_render(&o,bytes,400)==0);check(364,256,32767,0);
 for(unsigned i=256*4;i<400*4;i++)assert(bytes[i]==0);
 assert(atomic_load(&q.read)==620);
 assert(audio_output_render(&o,bytes,100)==0);assert(atomic_load(&q.read)==620);
 audio_output_pause(&o,false);assert(audio_output_render(&o,bytes,128)==0);check(620,128,0,32767);
 audio_output_volume(&o,0);assert(audio_output_render(&o,bytes,300)==0);check(748,300,16384,0);
 assert(atomic_load(&q.read)==1048);/* mute is not pause */
 audio_output_online(&o,false);assert(audio_output_render(&o,bytes,100)==0);assert(atomic_load(&q.read)==1048);
 audio_output_online(&o,true);audio_output_volume(&o,5);
 audio_output_flush(&o);assert(audio_output_render(&o,bytes,100)==100);
 for(unsigned i=0;i<400;i++)assert(bytes[i]==0);
 assert(o.current_gain==4096);
 /* Track discard must be serviced even with the transport offline or paused. */
 assert(bt_pcm_push(&q,samples,50,2)==50);audio_output_online(&o,false);
 bt_pcm_request_discard(&q);assert(bt_pcm_discard_pending(&q));
 assert(audio_output_render(&o,bytes,32)==0);assert(!bt_pcm_discard_pending(&q));
 assert(atomic_load(&q.read)==atomic_load(&q.write));assert(o.current_gain==0);
 audio_output_online(&o,true);audio_output_pause(&o,true);
 assert(bt_pcm_push(&q,samples,50,2)==50);
 bt_pcm_request_discard(&q);bt_pcm_request_discard(&q);
 assert(audio_output_render(&o,bytes,32)==0);assert(!bt_pcm_discard_pending(&q));
 for(unsigned i=0;i<128;i++)assert(bytes[i]==0);
 assert(atomic_load(&q.read)==atomic_load(&q.write));
 audio_output_pause(&o,false);assert(bt_pcm_push(&q,samples,100,2)==100);
 assert(audio_output_render(&o,bytes,32)==0);check(0,32,0,4096);
 /* Trial sound replaces music even while music is paused/offline. It must
  * not consume track PCM, but still acknowledge producer discard requests. */
 audio_output_online(&o,false);audio_output_pause(&o,true);audio_output_probe(&o,true);
 uint32_t cursor=atomic_load(&q.read);unsigned sounded=0;
 for(unsigned block=0;block<18;block++){
  assert(audio_output_render(&o,bytes,1000)==0);assert(atomic_load(&q.read)==cursor);
  for(unsigned i=0;i<2000;i++){int s=read_sample(bytes+2*i);assert(s>=-512&&s<=512);if(s)sounded++;}
  assert(audio_output_probe_ready(&o)==(block>=17));
 }
 assert(sounded&&o.current_gain==0);
 bt_pcm_request_discard(&q);assert(audio_output_render(&o,bytes,32)==0);
 assert(!bt_pcm_discard_pending(&q)&&atomic_load(&q.read)==atomic_load(&q.write));
 assert(bt_pcm_push(&q,samples,100,2)==100);audio_output_probe(&o,false);
 assert(!audio_output_probe_ready(&o));cursor=atomic_load(&q.read);
 assert(audio_output_render(&o,bytes,32)==0);assert(atomic_load(&q.read)==cursor);
 for(unsigned i=0;i<128;i++)assert(bytes[i]==0);
 audio_output_online(&o,true);audio_output_pause(&o,false);
 assert(audio_output_render(&o,bytes,32)==0);check(0,32,0,4096);
 puts("Audio output: signed gain/ramp, pause/resume, offline/discard/underrun; tone-only audition preserves music cursor and pause PASS");
}
