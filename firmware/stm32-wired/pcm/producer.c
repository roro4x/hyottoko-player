/* SPDX-License-Identifier: BSD-3-Clause */
#include "stream.h"
static int16_t staging[HY_PCM_WORDS];
static uint32_t frame;
void hy_pcm_pump(void) {
    while(hy_stream.state==HY_STREAM_RUNNING&&hy_pcm_queue_count(&hy_pcm)<HY_PCM_BLOCKS) {
        for(unsigned i=0;i<HY_PCM_FRAMES;i++) {
            int16_t value=(int16_t)((frame+i)%2048u)-1024;
            staging[2*i]=value;staging[2*i+1]=(int16_t)-value;
        }
        if(!hy_pcm_queue_push(&hy_pcm,staging,HY_PCM_FRAMES,2))return;
        frame+=HY_PCM_FRAMES;
    }
}
