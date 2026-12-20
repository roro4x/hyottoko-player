/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "stream.h"
#include "../clock_contract.h"
volatile hy_stream_diagnostic hy_stream;
volatile int16_t hy_dma_pcm[HY_STREAM_WORDS] __attribute__((aligned(4)));
_Static_assert(DMA2_Channel1_IRQn==56 && SAI1_IRQn==74,"L496 IRQ identities");
_Static_assert(DMA_CSELR_C1S_Pos==0,"RM0351 Table45 selector placement");
_Static_assert(SAI_xSR_OVRUDR==SAI_xIMR_OVRUDRIE && SAI_xSR_WCKCFG==SAI_xIMR_WCKCFGIE,"SAI error masks");
_Static_assert(SAI_xCLRFR_COVRUDR==SAI_xSR_OVRUDR && SAI_xCLRFR_CWCKCFG==SAI_xSR_WCKCFG,"SAI clear flags");
static const uint32_t dma_config=DMA_CCR_DIR|DMA_CCR_CIRC|DMA_CCR_MINC|
    DMA_CCR_PSIZE_0|DMA_CCR_MSIZE_0|DMA_CCR_PL_1|DMA_CCR_HTIE|DMA_CCR_TCIE|DMA_CCR_TEIE;
static bool clear_wait(volatile uint32_t *reg,uint32_t mask) {
    *reg&=~mask;
    for(uint32_t i=0;i<100000;i++)if(!(*reg&mask))return true;
    return false;
}
void hy_stream_abort(uint32_t reason) {
    GPIOB->BSRR=(1u<<16)|(1u<<13); /* RESET low and charge inhibit high first. */
    hy_stream.fault=reason;hy_stream.state=HY_STREAM_FAULT;
    SAI1_Block_A->IMR=0;
    SAI1_Block_A->CR1&=~(SAI_xCR1_DMAEN|SAI_xCR1_SAIEN);
    DMA2_Channel1->CCR&=~(DMA_CCR_EN|DMA_CCR_HTIE|DMA_CCR_TCIE|DMA_CCR_TEIE);
    DMA2->IFCR=DMA_IFCR_CGIF1;
    NVIC_DisableIRQ(DMA2_Channel1_IRQn);NVIC_DisableIRQ(SAI1_IRQn);
    NVIC_ClearPendingIRQ(DMA2_Channel1_IRQn);NVIC_ClearPendingIRQ(SAI1_IRQn);
    __DSB();hy_stream_error_latched();
}
bool hy_stream_start(void) {
    if(hy_stream.state==HY_STREAM_RUNNING||hy_stream.state==HY_STREAM_STARTING)return false;
    /* Startup uses immutable silence until the codec is ready in mute. */
    hy_pcm_init();
    hy_stream.state=HY_STREAM_STARTING;hy_stream.fault=0;
    hy_stream.half_events=0;hy_stream.full_events=0;
    GPIOB->BSRR=(1u<<16)|(1u<<13);
    NVIC_DisableIRQ(DMA2_Channel1_IRQn);NVIC_DisableIRQ(SAI1_IRQn);
    RCC->AHB1ENR|=RCC_AHB1ENR_DMA2EN;RCC->APB2ENR|=RCC_APB2ENR_SAI1EN;
    (void)RCC->APB2ENR;__DSB();
    if(!clear_wait(&DMA2_Channel1->CCR,DMA_CCR_EN)) {hy_stream_abort(HY_STREAM_DMA_DISABLE);return false;}
    if(!clear_wait(&SAI1_Block_A->CR1,SAI_xCR1_SAIEN)) {hy_stream_abort(HY_STREAM_SAI_DISABLE);return false;}
    SAI1_Block_A->IMR=0;
    SAI1_Block_A->CR1=STM32_WIRED_SAI_CR1_DISABLED;
    SAI1_Block_A->CR2=STM32_WIRED_SAI_CR2|SAI_xCR2_FFLUSH;
    SAI1_Block_A->FRCR=STM32_WIRED_SAI_FRCR;
    SAI1_Block_A->SLOTR=STM32_WIRED_SAI_SLOTR;
    SAI1_Block_A->CLRFR=0x77u; /* clear documented flags, excluding read-only FREQ */
    /* PA8/PA9/PA10 are SAI1 SCK/FS/SD, AF13. Preserve SWD and SD pins. */
    GPIOA->AFR[1]=(GPIOA->AFR[1]&~0xfffu)|0xdddu;
    GPIOA->OTYPER&=~(7u<<8);GPIOA->PUPDR&=~(63u<<16);
    GPIOA->OSPEEDR=(GPIOA->OSPEEDR&~(63u<<16))|(42u<<16);
    GPIOA->MODER=(GPIOA->MODER&~(63u<<16))|(42u<<16);
    for(uint32_t i=0;i<HY_STREAM_WORDS;i++)hy_dma_pcm[i]=0;
    DMA2_CSELR->CSELR=(DMA2_CSELR->CSELR&~DMA_CSELR_C1S)|(1u<<DMA_CSELR_C1S_Pos);
    DMA2_Channel1->CPAR=(uint32_t)&SAI1_Block_A->DR;
    DMA2_Channel1->CMAR=(uint32_t)hy_dma_pcm;
    DMA2_Channel1->CNDTR=HY_STREAM_WORDS;
    DMA2->IFCR=DMA_IFCR_CGIF1;
    SAI1_Block_A->IMR=SAI_xIMR_OVRUDRIE|SAI_xIMR_WCKCFGIE;
    NVIC_ClearPendingIRQ(DMA2_Channel1_IRQn);NVIC_ClearPendingIRQ(SAI1_IRQn);
    NVIC_SetPriority(DMA2_Channel1_IRQn,2);NVIC_SetPriority(SAI1_IRQn,1);
    __DMB();
    DMA2_Channel1->CCR=dma_config|DMA_CCR_EN;
    SAI1_Block_A->CR1|=SAI_xCR1_DMAEN;
    bool filled=false;
    for(uint32_t i=0;i<100000;i++)if(SAI1_Block_A->SR&SAI_xSR_FLVL) {filled=true;break;}
    if(!filled) {hy_stream_abort(HY_STREAM_FIFO_TIMEOUT);return false;}
    hy_stream.state=HY_STREAM_RUNNING;
    SAI1_Block_A->CR1|=SAI_xCR1_SAIEN;
    __DSB();
    if(SAI1_Block_A->SR&(SAI_xSR_OVRUDR|SAI_xSR_WCKCFG)) {
        hy_stream_abort((SAI1_Block_A->SR&SAI_xSR_WCKCFG)?HY_STREAM_CLOCK_ERROR:HY_STREAM_UNDERRUN);return false;
    }
    NVIC_EnableIRQ(SAI1_IRQn);NVIC_EnableIRQ(DMA2_Channel1_IRQn);
    return hy_stream.state==HY_STREAM_RUNNING;
}
void DMA2_Channel1_IRQHandler(void) {
    uint32_t flags=DMA2->ISR&(DMA_ISR_HTIF1|DMA_ISR_TCIF1|DMA_ISR_TEIF1);
    DMA2->IFCR=flags;
    if(hy_stream.state!=HY_STREAM_RUNNING)return;
    if(flags&DMA_ISR_TEIF1) {hy_stream_abort(HY_STREAM_DMA_ERROR);return;}
    if((flags&(DMA_ISR_HTIF1|DMA_ISR_TCIF1))==(DMA_ISR_HTIF1|DMA_ISR_TCIF1)) {hy_stream_abort(HY_STREAM_DMA_LATE);return;}
    if(flags&DMA_ISR_HTIF1) {hy_stream.half_events++;hy_pcm_half(0);}
    if(flags&DMA_ISR_TCIF1) {hy_stream.full_events++;hy_pcm_half(1);}
}
void SAI1_IRQHandler(void) {
    uint32_t errors=SAI1_Block_A->SR&SAI1_Block_A->IMR&(SAI_xSR_OVRUDR|SAI_xSR_WCKCFG);
    SAI1_Block_A->CLRFR=errors;
    if(errors)hy_stream_abort((errors&SAI_xSR_WCKCFG)?HY_STREAM_CLOCK_ERROR:HY_STREAM_UNDERRUN);
}
