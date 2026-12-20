/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "boot_sequence.h"
#include "stream.h"
#include "codec_target.h"
#include "sd_target.h"
#include "player.h"
#include "../clock_contract.h"
#define SAME(a,b) _Static_assert((a)==(b),#a " differs from official ST header")
SAME(HY_MSI_ON,RCC_CR_MSION); SAME(HY_MSI_READY,RCC_CR_MSIRDY);
SAME(HY_MSI_RANGE_MASK,RCC_CR_MSIRANGE);
SAME(HY_MSI_4MHZ,RCC_CR_MSIRANGE_6|RCC_CR_MSIRGSEL);
SAME(HY_HSE_ON,RCC_CR_HSEON); SAME(HY_HSE_READY,RCC_CR_HSERDY);
SAME(HY_HSE_BYPASS,RCC_CR_HSEBYP); SAME(HY_HSE_CSS,RCC_CR_CSSON);
SAME(HY_PLL_ON,RCC_CR_PLLON); SAME(HY_PLL_READY,RCC_CR_PLLRDY);
SAME(HY_SW_MASK,RCC_CFGR_SW); SAME(HY_SWS_MASK,RCC_CFGR_SWS);
SAME(HY_SW_PLL,RCC_CFGR_SW_PLL); SAME(HY_SWS_PLL,RCC_CFGR_SWS_PLL);
SAME(HY_BUS_MASK,RCC_CFGR_HPRE|RCC_CFGR_PPRE1|RCC_CFGR_PPRE2);
SAME(HY_PWR_ENABLE,RCC_APB1ENR1_PWREN); SAME(HY_VOS_MASK,PWR_CR1_VOS);
SAME(HY_VOS_RANGE1,PWR_CR1_VOS_0); SAME(HY_VOS_BUSY,PWR_SR2_VOSF);
SAME(HY_FLASH_MASK,FLASH_ACR_LATENCY|FLASH_ACR_ICEN|FLASH_ACR_DCEN);
SAME(HY_FLASH_4WS_CACHE,FLASH_ACR_LATENCY_4WS|FLASH_ACR_ICEN|FLASH_ACR_DCEN);
SAME(HY_SAI_MASK,RCC_CCIPR_SAI1SEL);
SAME(SRAM1_BASE,UINT32_C(0x20000000)); SAME(SRAM2_BASE,UINT32_C(0x10000000));

uint32_t SystemCoreClock=UINT32_C(4000000);
volatile uint32_t hy_data_sentinel=UINT32_C(0x48594f54);
volatile uint32_t hy_ticks;
/* Read with SWD; no printf/UART/semihosting dependency. */
volatile struct {uint32_t cookie,result,ready,sysclk,exception;} hy_diagnostic;
extern uint32_t g_pfnVectors;

void SystemInit(void) {
    SCB->CPACR|=(UINT32_C(15)<<20);
    SCB->VTOR=(uint32_t)&g_pfnVectors;
    __DSB();__ISB();
}
typedef void (*init_fn)(void);
extern init_fn __preinit_array_start[],__preinit_array_end[];
extern init_fn __init_array_start[],__init_array_end[];
void __libc_init_array(void) {
    for(init_fn *p=__preinit_array_start;p<__preinit_array_end;p++) (*p)();
    for(init_fn *p=__init_array_start;p<__init_array_end;p++) (*p)();
}
static volatile uint32_t *reg(hy_boot_reg r) {
    switch(r) {
    case HY_RCC_CR:return &RCC->CR;
    case HY_RCC_CFGR:return &RCC->CFGR;
    case HY_RCC_PLLCFGR:return &RCC->PLLCFGR;
    case HY_RCC_CCIPR:return &RCC->CCIPR;
    case HY_RCC_APB1ENR1:return &RCC->APB1ENR1;
    case HY_PWR_CR1:return &PWR->CR1;
    case HY_PWR_SR2:return &PWR->SR2;
    case HY_FLASH_ACR:return &FLASH->ACR;
    default:return (volatile uint32_t *)0;
    }
}
static uint32_t read_reg(void *ctx,hy_boot_reg r) {(void)ctx;return *reg(r);}
static void write_reg(void *ctx,hy_boot_reg r,uint32_t value) {
    (void)ctx;*reg(r)=value;__DSB();
}
static bool safe_outputs(void *ctx) {
    (void)ctx;
    RCC->AHB2ENR|=RCC_AHB2ENR_GPIOAEN|RCC_AHB2ENR_GPIOBEN|RCC_AHB2ENR_GPIOCEN;
    (void)RCC->AHB2ENR;__DSB();
    /* Set output latches BEFORE enabling their output drivers. */
    GPIOB->BSRR=(1u<<13)|(1u<<16); /* inhibit HIGH, codec reset LOW */
    GPIOA->BSRR=1u<<4;             /* microSD CS inactive */
    GPIOC->BSRR=1u<<(11+16);       /* status LED initially LOW */
    GPIOB->OTYPER&=~((1u<<0)|(1u<<13));
    GPIOB->OSPEEDR&=~((3u<<0)|(3u<<26));
    GPIOB->PUPDR&=~((3u<<0)|(3u<<24)|(3u<<26));
    GPIOB->MODER=(GPIOB->MODER&~((3u<<0)|(3u<<24)|(3u<<26)))|(1u<<0)|(1u<<26);
    GPIOA->OTYPER&=~(1u<<4);GPIOA->PUPDR&=~(3u<<8);GPIOA->OSPEEDR&=~(3u<<8);
    GPIOA->MODER=(GPIOA->MODER&~(3u<<8))|(1u<<8);
    GPIOC->OTYPER&=~(1u<<11);GPIOC->PUPDR&=~(3u<<22);GPIOC->OSPEEDR&=~(3u<<22);
    GPIOC->MODER=(GPIOC->MODER&~(3u<<22))|(1u<<22);
    __DSB();
    return (GPIOB->ODR&((1u<<13)|1u))==(1u<<13) && (GPIOA->ODR&(1u<<4));
}
__attribute__((noinline,noreturn)) void hy_boot_halt(void) {
    __disable_irq();for(;;)__WFI();
}
static void exception_halt(uint32_t reason) {
    (void)safe_outputs(0);
    if(hy_stream.state==HY_STREAM_RUNNING || hy_stream.state==HY_STREAM_STARTING)hy_stream_abort(HY_STREAM_CPU_ERROR);
    hy_diagnostic.ready=0;hy_diagnostic.exception=reason;hy_boot_halt();
}
void hy_stream_error_latched(void) {hy_diagnostic.ready=0;}
void NMI_Handler(void) {exception_halt(1);}
void HardFault_Handler(void) {exception_halt(2);}
void MemManage_Handler(void) {exception_halt(3);}
void BusFault_Handler(void) {exception_halt(4);}
void UsageFault_Handler(void) {exception_halt(5);}
void SysTick_Handler(void) {hy_ticks++;hy_codec_time_tick();}
__attribute__((noinline,noreturn)) void hy_boot_idle(void) {
    uint32_t previous=0;bool led=false;
    for(;;) {
        if(hy_player_state==HY_PLAYER_DONE){__WFI();continue;}
        if(hy_stream.state!=HY_STREAM_RUNNING||hy_player_state==HY_PLAYER_ERROR)hy_boot_halt();
        hy_pcm_pump();
        if(hy_player_state==HY_PLAYER_DRAINING&&hy_pcm_mode==HY_PCM_SILENCE) {
            if(!hy_player_finish())hy_boot_halt();
            continue;
        }
        uint32_t now=hy_ticks;
        if((uint32_t)(now-previous)>=500) {
            previous=now;led=!led;GPIOC->BSRR=1u<<(led?11:27);
        }
        __WFI();
    }
}
int main(void) {
    const hy_boot_io io={0,read_reg,write_reg,safe_outputs};
    hy_diagnostic.cookie=hy_data_sentinel;
    hy_diagnostic.result=hy_boot_run(&io,100000);
    if(hy_diagnostic.result!=HY_BOOT_OK) hy_boot_halt();
    SystemCoreClock=STM32_WIRED_SYSCLK_HZ;
    hy_diagnostic.sysclk=SystemCoreClock;
    /* Nominal tick period is 79027/79027200 seconds, not exactly 1ms. */
    if(SysTick_Config(SystemCoreClock/1000u)!=0) hy_boot_halt();
    hy_diagnostic.ready=1;
    if(!hy_stream_start())hy_boot_halt();
    hy_diagnostic.ready=0;
    hy_codec_result=hy_codec_start();
    if(hy_codec_result!=AIC_OK) {hy_stream_abort(9);hy_boot_halt();}
    hy_sd_result=hy_sd_bind();
    if(hy_sd_result==SD_OK)hy_sd_result=sd_card_initialize(&hy_sd_card);
    if(hy_sd_result!=SD_OK) {hy_stream_abort(14);hy_boot_halt();}
    if(!hy_player_open())hy_boot_halt();
    hy_pcm_pump();
    if(hy_player_state==HY_PLAYER_ERROR)hy_boot_halt();
    if(aic3206_mute(&hy_codec,false)!=AIC_OK) {hy_stream_abort(9);hy_boot_halt();}
    if(!hy_pcm_enable()) {hy_stream_abort(HY_PCM_STARVED);hy_boot_halt();}
    if(hy_player_state==HY_PLAYER_FILLING)hy_player_state=HY_PLAYER_RUNNING;
    hy_diagnostic.ready=1;
    hy_boot_idle();
}
