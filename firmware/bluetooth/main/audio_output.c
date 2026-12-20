/* SPDX-License-Identifier: BSD-3-Clause */
#include "audio_output.h"
#include <string.h>
static const uint32_t gains[9]={0,256,512,1024,2048,4096,8192,16384,32767};
void audio_output_init(audio_output *o,bt_pcm_ring *ring){
 o->ring=ring;o->current_gain=0;atomic_init(&o->requested_gain,gains[5]);
 atomic_init(&o->paused,false);atomic_init(&o->online,false);
 pairing_tone_init(&o->probe);
}
void audio_output_volume(audio_output *o,unsigned level){
 if(level>8)level=8;
 atomic_store_explicit(&o->requested_gain,gains[level],memory_order_relaxed);
}
void audio_output_pause(audio_output *o,bool paused){atomic_store_explicit(&o->paused,paused,memory_order_relaxed);}
void audio_output_online(audio_output *o,bool online){atomic_store_explicit(&o->online,online,memory_order_relaxed);}
void audio_output_probe(audio_output *o,bool active){pairing_tone_set_active(&o->probe,active);}
bool audio_output_probe_ready(const audio_output *o){return pairing_tone_ready(&o->probe);}
void audio_output_flush(audio_output *o){bt_pcm_flush(o->ring);o->current_gain=0;pairing_tone_flush(&o->probe);}
size_t audio_output_render(audio_output *o,uint8_t *dst,size_t frames){
 if(!dst||frames>SIZE_MAX/4)return 0;
 if(bt_pcm_service_discard(o->ring))o->current_gain=0;
 if(pairing_tone_render(&o->probe,dst,frames)){o->current_gain=0;return 0;}
 if(!atomic_load_explicit(&o->online,memory_order_relaxed)){
  memset(dst,0,frames*4);o->current_gain=0;return 0;
 }
 bool paused=atomic_load_explicit(&o->paused,memory_order_relaxed);
 uint32_t target=paused?0:atomic_load_explicit(&o->requested_gain,memory_order_relaxed);
 size_t consume=frames;
 /* Fade while consuming, then freeze the read cursor. Volume=0 keeps time. */
 if(paused&&consume>(o->current_gain+127u)/128u)consume=(o->current_gain+127u)/128u;
 size_t got=bt_pcm_read(o->ring,dst,consume);
 for(size_t i=0;i<consume;i++){
  uint32_t g=o->current_gain;
  if(g<target)g=target-g>128u?g+128u:target;
  else if(g>target)g=g-target>128u?g-128u:target;
  o->current_gain=g;
  for(unsigned ch=0;ch<2;ch++){
   uint8_t *p=dst+i*4+ch*2;uint32_t raw=(uint32_t)p[0]|(uint32_t)p[1]<<8;
   int32_t sample=raw<=32767u?(int32_t)raw:(int32_t)raw-65536;
   uint16_t scaled=(uint16_t)((sample*(int32_t)g)/32768);
   p[0]=(uint8_t)scaled;p[1]=(uint8_t)(scaled>>8);
  }
 }
 memset(dst+consume*4,0,(frames-consume)*4);return consume-got;
}
