/* SPDX-License-Identifier: BSD-3-Clause */
#include "pairing_tone.h"
/* Two 100ms tones, 200ms apart, every two seconds. 1378.125Hz sine, peak
 * 512/32768 (-36.1dBFS), 10ms fades. This does not bound acoustic SPL. */
static const int16_t wave[32]={0,100,196,284,362,426,473,502,512,502,473,426,362,284,196,100,
 0,-100,-196,-284,-362,-426,-473,-502,-512,-502,-473,-426,-362,-284,-196,-100};
void pairing_tone_init(pairing_tone *t){atomic_init(&t->request,0);atomic_init(&t->completed,0);t->observed=0;t->frame=0;}
void pairing_tone_set_active(pairing_tone *t,bool active){
 uint32_t epoch=atomic_load_explicit(&t->request,memory_order_relaxed);
 if((epoch&1u)!=(unsigned)active)atomic_store_explicit(&t->request,epoch+1u,memory_order_relaxed);
}
void pairing_tone_flush(pairing_tone *t){t->frame=0;t->observed=0;atomic_store_explicit(&t->completed,0,memory_order_relaxed);}
bool pairing_tone_ready(const pairing_tone *t){
 uint32_t epoch=atomic_load_explicit(&t->request,memory_order_relaxed);
 return (epoch&1u)&&atomic_load_explicit(&t->completed,memory_order_relaxed)==epoch;
}
bool pairing_tone_render(pairing_tone *t,uint8_t *data,size_t frames){
 uint32_t epoch=atomic_load_explicit(&t->request,memory_order_relaxed);
 if(!(epoch&1u)){
  t->observed=0;t->frame=0;return false;
 }
 if(t->observed!=epoch){t->frame=0;t->observed=epoch;}
 for(size_t i=0;i<frames;i++){
  uint32_t position=t->frame;
  if(position>=13230u&&position<17640u)position-=13230u;
  int16_t sample=0;
  if(position<4410u){
   uint32_t envelope=position<441u?position:441u;
   if(4409u-position<envelope)envelope=4409u-position;
   sample=(int16_t)((int32_t)wave[position%32u]*(int32_t)envelope/441);
  }
  uint16_t bits=(uint16_t)sample;
  data[4*i]=(uint8_t)bits;data[4*i+1]=(uint8_t)(bits>>8);
  data[4*i+2]=(uint8_t)bits;data[4*i+3]=(uint8_t)(bits>>8);
  t->frame++;
  if(t->frame==17640u)atomic_store_explicit(&t->completed,epoch,memory_order_relaxed);
  if(t->frame==88200u)t->frame=0;
 }
 return true;
}
