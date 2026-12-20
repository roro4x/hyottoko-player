/* MP3 decoder bring-up and MCU timing probe. Not the player application.
 * Uses whole flash-resident test files; SD/DMA/audio are not exercised here.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define MINIMP3_ONLY_MP3
#define MINIMP3_NO_SIMD
#define MINIMP3_IMPLEMENTATION
#include "minimp3.h"

#ifdef PICO_ON_DEVICE
#include "pico/stdlib.h"
#include "pico/multicore.h"
#include "hardware/clocks.h"
static uint32_t now_us(void) { return time_us_32(); }
#else
#include <time.h>
static uint32_t now_us(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint32_t)((uint64_t)t.tv_sec*1000000+t.tv_nsec/1000);
}
#endif

/* Context and PCM in BSS. Decoder's automatic scratch uses the worker stack. */
static mp3dec_t decoder;
static mp3d_sample_t pcm[MINIMP3_MAX_SAMPLES_PER_FRAME];
struct fixture { const char *name; const unsigned char *data; size_t bytes; int hz; int channels; };

static int run_probe(const struct fixture *f, FILE *pcm_out) {
    mp3dec_init(&decoder);
    size_t offset=0;
    unsigned frames=0, samples=0, max_frame_us=0;
    int hz=0,channels=0;
    uint32_t start=now_us();
    while(offset<f->bytes) {
        mp3dec_frame_info_t info={0};
        uint32_t before=now_us();
        int n=mp3dec_decode_frame(&decoder,f->data+offset,(int)(f->bytes-offset),pcm,&info);
        uint32_t elapsed=now_us()-before;
        if(elapsed>max_frame_us)max_frame_us=elapsed;
        if(info.frame_bytes<=0 || (size_t)info.frame_bytes>f->bytes-offset)break;
        offset+=(size_t)info.frame_bytes;
        if(!n)continue;
        if(n>1152 || info.channels<1 || info.channels>2 || info.hz<=0)return 2;
        if(frames && (hz!=info.hz || channels!=info.channels))return 3;
        hz=info.hz;channels=info.channels;
        if(pcm_out && fwrite(pcm,sizeof(*pcm),(size_t)n*channels,pcm_out)!=(size_t)n*channels)return 4;
        frames++;samples+=(unsigned)n;
    }
    uint32_t elapsed=now_us()-start;
    printf("{\"name\":\"%s\",\"bytes\":%u,\"consumed\":%u,\"frames\":%u,"
           "\"pcm_frames\":%u,\"hz\":%d,\"channels\":%d,\"elapsed_us\":%u,"
           "\"max_frame_us\":%u,\"audio_duration_us\":%u}\n",
           f->name,(unsigned)f->bytes,(unsigned)offset,frames,samples,hz,channels,
           elapsed,max_frame_us,hz ? (unsigned)((uint64_t)samples*1000000/hz):0);
    return (!frames || (f->hz && f->hz!=hz) || (f->channels && f->channels!=channels)) ? 5:0;
}

#ifdef PICO_ON_DEVICE
#include "vectors.h"
/* 32 KiB in main SRAM, not the default 4 KiB scratch-bank stack. */
static uint32_t worker_stack[8192] __attribute__((aligned(8)));
static void worker(void) {
    printf("{\"probe\":\"minimp3\",\"target\":\"RP2354A-A4\",\"sys_hz\":%u,"
           "\"worker_stack_bytes\":%u}\n",(unsigned)clock_get_hz(clk_sys),(unsigned)sizeof(worker_stack));
    int errors=0;
    for(size_t i=0;i<sizeof(fixtures)/sizeof(fixtures[0]);i++)errors+=run_probe(&fixtures[i],NULL)!=0;
    printf("{\"probe_errors\":%d,\"note\":\"flash fixtures only; not SD or audio test\"}\n",errors);
    while(true)__wfi();
}
int main(void) {
    stdio_init_all();
    sleep_ms(300);
    multicore_launch_core1_with_stack(worker,worker_stack,sizeof(worker_stack));
    while(true)__wfi();
}
#else
int main(int argc,char **argv) {
    if(argc!=3)return 64;
    FILE *f=fopen(argv[1],"rb");if(!f)return 65;
    if(fseek(f,0,SEEK_END)){fclose(f);return 66;}
    long len=ftell(f);rewind(f);
    if(len<=0 || len>1024*1024){fclose(f);return 67;}
    unsigned char *data=malloc((size_t)len);if(!data){fclose(f);return 68;}
    if(fread(data,1,(size_t)len,f)!=(size_t)len){fclose(f);free(data);return 69;}
    fclose(f);
    FILE *out=fopen(argv[2],"wb");if(!out){free(data);return 70;}
    struct fixture fixture={"host",data,(size_t)len,0,0};
    int result=run_probe(&fixture,out);
    if(fclose(out) && !result)result=71;
    free(data);return result;
}
#endif
