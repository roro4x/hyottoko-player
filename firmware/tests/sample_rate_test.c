/* SPDX-License-Identifier: BSD-3-Clause */
#include "sample_rate.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
static size_t convert(unsigned rate,unsigned channels,const int16_t *in,size_t n,
                      int16_t *out,size_t block,size_t capacity){
 sample_rate s;assert(sample_rate_init(&s,rate,channels));size_t fed=0,written=0;
 size_t used=999;assert(sample_rate_process(&s,in,n,&used,NULL,0,false)==0&&used==0);
 while(fed<n){
  size_t chunk=n-fed;if(chunk>block)chunk=block;size_t consumed=0;
  size_t count=sample_rate_process(&s,in+fed*channels,chunk,&consumed,out+2*written,capacity,false);
  assert(consumed||count);assert(consumed<=chunk&&count<=capacity);
  fed+=consumed;written+=count;
 }
 while(!sample_rate_finished(&s)){
  size_t consumed=999;
  size_t count=sample_rate_process(&s,NULL,0,&consumed,out+2*written,capacity,true);
  assert(consumed==0);assert(count||sample_rate_finished(&s));written+=count;
 }
 assert(written==((uint64_t)n*44100+rate-1)/rate);
 assert(s.input_frames==n&&s.output_frames==written);
 used=999;assert(sample_rate_process(&s,in,n,&used,out,capacity,false)==0&&used==0);
 return written;
}
int main(void){
 sample_rate bad;assert(!sample_rate_init(&bad,96000,2));assert(!sample_rate_init(&bad,8000,0));
 const unsigned rates[]={8000,11025,12000,16000,22050,24000,32000,44100,48000};
 const size_t lengths[]={0,1,47,48,49,95,96,127,128,129,1152,4411};
 for(size_t r=0;r<sizeof(rates)/sizeof(rates[0]);r++)for(unsigned ch=1;ch<=2;ch++){
  for(size_t k=0;k<sizeof(lengths)/sizeof(lengths[0]);k++){
   size_t n=lengths[k],limit=((uint64_t)n*44100+rates[r]-1)/rates[r];
   int16_t *in=calloc(n*ch+1,sizeof(int16_t));
   int16_t *a=calloc((limit+512)*2,sizeof(int16_t)),*b=calloc((limit+512)*2,sizeof(int16_t));assert(in&&a&&b);
   for(size_t i=0;i<n;i++){in[i*ch]=(int16_t)(15000*sin(i*.193));if(ch==2)in[2*i+1]=0;}
   size_t na=convert(rates[r],ch,in,n,a,2000,257),nb=convert(rates[r],ch,in,n,b,17,1);
   assert(na==nb&&!memcmp(a,b,na*2*sizeof(*a)));
   for(size_t i=0;i<na;i++){
    if(ch==1)assert(a[2*i]==a[2*i+1]);else assert(a[2*i+1]==0);
    if(rates[r]==44100)assert(a[2*i]==in[i*ch]);
   }
   for(size_t i=0;i<n;i++)in[i*ch]=10000;
   na=convert(rates[r],ch,in,n,a,31,128);
   for(size_t i=300;i+300<na;i++)assert(abs(a[2*i]-10000)<=1);
   free(in);free(a);free(b);
  }
 }
 printf("All 9 MP3 rates: exact lengths, chunk/capacity invariance, DC, mono/stereo isolation, 44.1k bit-exact and EOF/reset PASS; state=%zu bytes\n",sizeof(sample_rate));
}
