/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "stream.h"
hy_pcm_queue hy_pcm;
volatile uint32_t hy_pcm_mode,hy_pcm_filled,hy_pcm_blocks_copied;
static unsigned expected_half;
static volatile uint32_t ending;
void hy_pcm_init(void) {
    hy_pcm_queue_init(&hy_pcm);hy_pcm_mode=HY_PCM_SILENCE;
    hy_pcm_filled=0;hy_pcm_blocks_copied=0;expected_half=0;ending=0;
}
void hy_pcm_end(void) {__DMB();ending=1;}
bool hy_pcm_enable(void) {
    uint32_t saved=__get_PRIMASK();__disable_irq();
    bool ok=hy_stream.state==HY_STREAM_RUNNING&&hy_pcm_mode==HY_PCM_SILENCE&&hy_pcm_queue_count(&hy_pcm)>=2;
    if(ok) {hy_pcm_filled=0;hy_pcm_mode=HY_PCM_FEED;__DMB();}
    __set_PRIMASK(saved);return ok;
}
static bool margin(unsigned half,unsigned reserve) {
    uint32_t n=DMA2_Channel1->CNDTR;
    if(half==0)return n>=reserve&&n<=HY_PCM_WORDS;
    return n>=HY_PCM_WORDS+reserve&&n<=2*HY_PCM_WORDS;
}
bool hy_pcm_request_silence(void) {
    uint32_t saved=__get_PRIMASK();__disable_irq();
    bool ok=hy_stream.state==HY_STREAM_RUNNING;
    if(ok&&hy_pcm_mode==HY_PCM_FEED) {hy_pcm_filled=0;hy_pcm_mode=HY_PCM_ZERO;__DMB();}
    if(ok&&hy_pcm_mode==HY_PCM_PAUSED)hy_pcm_mode=HY_PCM_SILENCE;
    __set_PRIMASK(saved);return ok;
}
bool hy_pcm_pause(void) {
    uint32_t saved=__get_PRIMASK();__disable_irq();
    bool ok=hy_stream.state==HY_STREAM_RUNNING;
    if(ok&&hy_pcm_mode==HY_PCM_FEED){hy_pcm_filled=0;hy_pcm_mode=HY_PCM_PAUSING;}
    else if(ok&&hy_pcm_mode==HY_PCM_SILENCE)hy_pcm_mode=HY_PCM_PAUSED;
    else if(hy_pcm_mode!=HY_PCM_PAUSED&&hy_pcm_mode!=HY_PCM_PAUSING)ok=false;
    __DMB();__set_PRIMASK(saved);return ok;
}
bool hy_pcm_resume(void) {
    uint32_t saved=__get_PRIMASK();__disable_irq();
    unsigned count=hy_pcm_queue_count(&hy_pcm);
    bool ok=hy_stream.state==HY_STREAM_RUNNING&&hy_pcm_mode==HY_PCM_PAUSED&&(count||ending);
    if(ok){hy_pcm_filled=0;hy_pcm_mode=count?HY_PCM_FEED:HY_PCM_ZERO;}
    __DMB();__set_PRIMASK(saved);return ok;
}
bool hy_pcm_clear(void) {
    uint32_t saved=__get_PRIMASK();__disable_irq();
    bool ok=hy_stream.state==HY_STREAM_RUNNING&&(hy_pcm_mode==HY_PCM_SILENCE||hy_pcm_mode==HY_PCM_PAUSED);
    if(ok){hy_pcm_queue_init(&hy_pcm);ending=0;hy_pcm_filled=0;}
    __DMB();__set_PRIMASK(saved);return ok;
}
void hy_pcm_half(unsigned half) {
    if(half!=expected_half){hy_stream_abort(HY_PCM_EVENT_ORDER);return;}
    expected_half^=1u;
    if(hy_pcm_mode==HY_PCM_SILENCE||hy_pcm_mode==HY_PCM_PAUSED)return;
    unsigned frames=0;const int16_t *src=0;
    if(hy_pcm_mode==HY_PCM_FEED) {
        src=hy_pcm_queue_front(&hy_pcm,&frames);
        if(!src) {
            if(!ending){hy_stream_abort(HY_PCM_STARVED);return;}
            hy_pcm_filled=0;hy_pcm_mode=HY_PCM_ZERO;
        }
    }
    uint32_t saved=__get_PRIMASK();__disable_irq();
    /* DMA continues with IRQs masked. Entry margin128 words (~1.45ms)
     * is conditional on bounded CPU/bus latency; it is not a hardware lock. */
    if(!margin(half,128)) {hy_stream_abort(HY_PCM_DEADLINE);__set_PRIMASK(saved);return;}
    uint32_t start=DWT->CYCCNT;
    volatile int16_t *dst=&hy_dma_pcm[half*HY_PCM_WORDS];
    for(unsigned i=0;i<HY_PCM_WORDS;i+=16) {
        if(!margin(half,64)) {hy_stream_abort(HY_PCM_DEADLINE);__set_PRIMASK(saved);return;}
        if((uint32_t)(DWT->CYCCNT-start)>10000u) {hy_stream_abort(HY_PCM_COPY_BUDGET);__set_PRIMASK(saved);return;}
        uint32_t errors=SAI1_Block_A->SR&(SAI_xSR_OVRUDR|SAI_xSR_WCKCFG);
        if(errors) {
            hy_stream_abort(errors&SAI_xSR_WCKCFG?HY_STREAM_CLOCK_ERROR:HY_STREAM_UNDERRUN);
            __set_PRIMASK(saved);return;
        }
        for(unsigned j=0;j<16;j++)dst[i+j]=src?src[i+j]:0;
    }
    __DSB();
    if(!margin(half,64)) {hy_stream_abort(HY_PCM_DEADLINE);__set_PRIMASK(saved);return;}
    if((uint32_t)(DWT->CYCCNT-start)>10000u) {hy_stream_abort(HY_PCM_COPY_BUDGET);__set_PRIMASK(saved);return;}
    if(src)(void)hy_pcm_queue_release(&hy_pcm);
    hy_pcm_filled|=1u<<half;hy_pcm_blocks_copied++;
    if(hy_pcm_mode==HY_PCM_ZERO&&hy_pcm_filled==3)hy_pcm_mode=HY_PCM_SILENCE;
    if(hy_pcm_mode==HY_PCM_PAUSING&&hy_pcm_filled==3)hy_pcm_mode=HY_PCM_PAUSED;
    __set_PRIMASK(saved);
}
