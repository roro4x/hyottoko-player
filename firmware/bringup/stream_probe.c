/* SPDX-License-Identifier: BSD-3-Clause
 * Flash MP3 -> core1 decoder -> SPSC queue -> DMA/PIO -> muted codec.
 * NO SD, NO headphones unmute, NOT player application or real-time proof.
 */
#include <stdio.h>
#include <string.h>
#include <stdatomic.h>
#include "pico/stdlib.h"
#include "pico/multicore.h"
#include "hardware/clocks.h"
#include "aic3206_pico.h"
#include "i2s_pcm.h"
#include "hyottoko_pinmap.h"
#define MINIMP3_ONLY_MP3
#define MINIMP3_NO_SIMD
#define MINIMP3_IMPLEMENTATION
#include "minimp3.h"
struct fixture {const char *name;const unsigned char *data;size_t bytes;int hz,channels;};
#include "vectors.h"
static pcm_queue queue;
static i2s_pcm_stream stream;
static uint32_t worker_stack[8192] __attribute__((aligned(8)));
static mp3dec_t decoder;
static int16_t pcm[MINIMP3_MAX_SAMPLES_PER_FRAME],staging[PCM_BLOCK_FRAMES*2];
static _Atomic(bool) cancelled,done,decode_error;
static _Atomic(uint32_t) decoded_frames;
static bool publish(unsigned n) {
    while(!pcm_queue_push(&queue,staging,n,2)){
        if(atomic_load_explicit(&cancelled,memory_order_acquire))return false;
        tight_loop_contents();
    }
    return true;
}
static void worker(void) {
    const struct fixture *f=&fixtures[0];size_t offset=0;unsigned fill=0;
    mp3dec_init(&decoder);
    while(offset<f->bytes&&!atomic_load_explicit(&cancelled,memory_order_acquire)) {
        mp3dec_frame_info_t info={0};int n=mp3dec_decode_frame(&decoder,f->data+offset,(int)(f->bytes-offset),pcm,&info);
        if(info.frame_bytes<=0||(size_t)info.frame_bytes>f->bytes-offset){atomic_store(&decode_error,true);break;}
        offset+=(size_t)info.frame_bytes;if(!n)continue;
        if(n>1152||info.channels!=2||info.hz!=44100){atomic_store(&decode_error,true);break;}
        unsigned consumed=0;
        while(consumed<(unsigned)n) {
            unsigned count=PCM_BLOCK_FRAMES-fill;if(count>(unsigned)n-consumed)count=(unsigned)n-consumed;
            memcpy(staging+fill*2,pcm+consumed*2,count*2*sizeof(int16_t));fill+=count;consumed+=count;
            if(fill==PCM_BLOCK_FRAMES){if(!publish(fill))goto end;fill=0;}
        }
        atomic_store_explicit(&decoded_frames,atomic_load_explicit(&decoded_frames,memory_order_relaxed)+(uint32_t)n,memory_order_relaxed);
    }
    if(fill&&!atomic_load(&cancelled)&&!atomic_load(&decode_error))(void)publish(fill);
end:
    atomic_store_explicit(&done,true,memory_order_release);
    while(true)__wfi();
}
int main(void) {
    set_sys_clock_khz(120000,true);stdio_init_all();pcm_queue_init(&queue);
    atomic_init(&cancelled,false);atomic_init(&done,false);atomic_init(&decode_error,false);
    atomic_init(&decoded_frames,0);
    aic3206 codec;aic_pico_context bus;
    printf("STREAM_PROBE: flash44100 stereo, codec stays MUTED, NO SD\n");
    if(aic3206_pico_bind(&codec,&bus,i2c0,HYOTTOKO_I2C_SDA_PIN,HYOTTOKO_I2C_SCL_PIN,HYOTTOKO_AUDIO_RESET_PIN)!=AIC_OK)return 1;
    sleep_ms(100);
    if(!i2s_pcm_start(&stream,&queue,pio0,0,HYOTTOKO_I2S_DATA_PIN,HYOTTOKO_I2S_BCLK_PIN,44100)){aic3206_abort(&codec);return 2;}
    aic_result e=aic3206_start(&codec,44100);
    if(e!=AIC_OK||stream.fault){aic3206_abort(&codec);i2s_pcm_stop(&stream);return 3;}
    uint32_t zeros_before=stream.zero_blocks;
    multicore_launch_core1_with_stack(worker,worker_stack,sizeof(worker_stack));
    absolute_time_t deadline=make_timeout_time_ms(10000),drain=nil_time;
    bool failed=false;
    while(true) {
        if(stream.fault||atomic_load(&decode_error)||time_reached(deadline)){failed=true;break;}
        if(atomic_load_explicit(&done,memory_order_acquire)) {
            if(is_nil_time(drain))drain=make_timeout_time_ms(((PCM_QUEUE_BLOCKS+2)*PCM_BLOCK_FRAMES*1000+44099)/44100+10);
            if(time_reached(drain))break;
        }
        sleep_ms(1);
    }
    atomic_store_explicit(&cancelled,true,memory_order_release);
    if(failed)aic3206_abort(&codec);
    else {e=aic3206_stop(&codec);if(e!=AIC_OK)aic3206_abort(&codec);}
    i2s_pcm_stop(&stream);
    /* Reset core1 only after cancelling producer; stream/queue are not reused. */
    multicore_reset_core1();
    printf("STREAM_RESULT failed=%u codec=%u decoded_frames=%lu dma_blocks=%lu empty_blocks_after_launch=%lu fault=%u\n",failed,(unsigned)e,(unsigned long)atomic_load(&decoded_frames),(unsigned long)stream.completed_blocks,(unsigned long)(stream.zero_blocks-zeros_before),stream.fault);
    printf("Need logic-analyser data/clock capture; host tests and compile do not prove MCU playback\n");
    while(true)tight_loop_contents();
}
