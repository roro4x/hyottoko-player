/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "codec_target.h"
#include "i2c_bus.h"
#include "../stream/stream.h"
#include "../clock_contract.h"
#include <stddef.h>
#define SAME(a,b) _Static_assert((a)==(b),#a " differs from ST device header")
SAME(HY_I2C_TXIS,I2C_ISR_TXIS);SAME(HY_I2C_RXNE,I2C_ISR_RXNE);
SAME(HY_I2C_TC,I2C_ISR_TC);SAME(HY_I2C_STOPF,I2C_ISR_STOPF);
SAME(HY_I2C_NACKF,I2C_ISR_NACKF);SAME(HY_I2C_BERR,I2C_ISR_BERR);
SAME(HY_I2C_ARLO,I2C_ISR_ARLO);SAME(HY_I2C_OVR,I2C_ISR_OVR);
SAME(HY_I2C_BUSY,I2C_ISR_BUSY);SAME(HY_I2C_START,I2C_CR2_START);
SAME(HY_I2C_READ,I2C_CR2_RD_WRN);SAME(HY_I2C_AUTOEND,I2C_CR2_AUTOEND);
/* PCLK1=79.0272 MHz. Presc15, setup9, hold4, SCL high/low49.
 * Deliberately below100kHz; conditional on standard-mode edge limits. */
#define HY_I2C_TIMING UINT32_C(0xf0943131)
SAME(HY_I2C_TIMING,(15u<<I2C_TIMINGR_PRESC_Pos)|(9u<<I2C_TIMINGR_SCLDEL_Pos)|
     (4u<<I2C_TIMINGR_SDADEL_Pos)|(49u<<I2C_TIMINGR_SCLH_Pos)|49u);
aic3206 hy_codec;
volatile uint32_t hy_codec_result;
hy_i2c_bus hy_codec_bus;
static volatile bool healthy,time_active;
static uint32_t previous_cycle,elapsed_ms;
static uint64_t fractional_cycles_ms;
/* Freestanding driver dependency. No heap/libc in the linked image. */
void *memset(void *dst,int value,size_t n) {
    unsigned char *p=dst;for(size_t i=0;i<n;i++)p[i]=(unsigned char)value;return dst;
}
static uint32_t now_ms(void *ctx) {
    (void)ctx;uint32_t saved=__get_PRIMASK();__disable_irq();
    uint32_t cycle=DWT->CYCCNT;
    fractional_cycles_ms+=(uint64_t)(uint32_t)(cycle-previous_cycle)*1000u;
    previous_cycle=cycle;
    elapsed_ms+=(uint32_t)(fractional_cycles_ms/STM32_WIRED_SYSCLK_HZ);
    fractional_cycles_ms%=STM32_WIRED_SYSCLK_HZ;
    uint32_t result=elapsed_ms;__set_PRIMASK(saved);return result;
}
void hy_codec_time_tick(void) {if(time_active)(void)now_ms(0);}
static bool alive(void *ctx) {(void)ctx;return healthy&&hy_stream.state==HY_STREAM_RUNNING;}
static void emergency(void *ctx) {
    (void)ctx;GPIOB->BSRR=(1u<<16)|(1u<<13);healthy=false;
    I2C1->CR1&=~I2C_CR1_PE;
    RCC->APB1RSTR1|=RCC_APB1RSTR1_I2C1RST;__DSB();
    RCC->APB1RSTR1&=~RCC_APB1RSTR1_I2C1RST;__DSB();
}
static uint32_t read_reg(void *ctx,hy_i2c_reg reg) {
    (void)ctx;return reg==HY_I2C_ISR?I2C1->ISR:I2C1->RXDR;
}
static void write_reg(void *ctx,hy_i2c_reg reg,uint32_t value) {
    (void)ctx;
    if(reg==HY_I2C_CR2)I2C1->CR2=value;
    else if(reg==HY_I2C_ICR)I2C1->ICR=value;
    else if(reg==HY_I2C_TXDR)I2C1->TXDR=value;
}
static bool write_codec(void *ctx,uint8_t reg,uint8_t value) {
    (void)ctx;return hy_i2c_write(&hy_codec_bus,AIC3206_I2C_ADDRESS,reg,value);
}
static bool read_codec(void *ctx,uint8_t reg,uint8_t *value) {
    (void)ctx;return hy_i2c_read(&hy_codec_bus,AIC3206_I2C_ADDRESS,reg,value);
}
static void reset_codec(void *ctx,bool release) {
    (void)ctx;GPIOB->BSRR=release&&alive(0)?1u:1u<<16;
}
static void sleep_ms(void *ctx,uint32_t ms) {
    (void)ctx;
    if(ms>5000u||!alive(0)){emergency(0);return;}
    /* Extra nominal millisecond avoids integer/phase undersleep. Stable
     * external oscillator and nominal SYSCLK remain prerequisites. */
    uint32_t required=(uint32_t)(((uint64_t)(ms+1u)*STM32_WIRED_SYSCLK_HZ+999u)/1000u);
    uint32_t start=DWT->CYCCNT,last=start,stalled=0;
    for(;;) {
        uint32_t cycle=DWT->CYCCNT;
        if(!alive(0)){emergency(0);return;}
        if((uint32_t)(cycle-start)>=required)return;
        if(cycle==last) {if(++stalled>=100000u){emergency(0);return;}}
        else {last=cycle;stalled=0;}
    }
}
aic_result hy_codec_start(void) {
    healthy=false;time_active=false;GPIOB->BSRR=1u<<16;
    if(hy_stream.state!=HY_STREAM_RUNNING)return AIC_STATE;
    CoreDebug->DEMCR|=CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT=0;DWT->CTRL|=DWT_CTRL_CYCCNTENA_Msk;
    previous_cycle=DWT->CYCCNT;elapsed_ms=0;fractional_cycles_ms=0;
    bool running=false;
    for(uint32_t i=0;i<100000;i++)if(DWT->CYCCNT!=previous_cycle){running=true;break;}
    if(!running)return AIC_IO;
    time_active=true;healthy=true;
    RCC->APB1ENR1|=RCC_APB1ENR1_I2C1EN;(void)RCC->APB1ENR1;__DSB();
    RCC->CCIPR&=~RCC_CCIPR_I2C1SEL; /* PCLK1; leave SAI selector intact */
    RCC->APB1RSTR1|=RCC_APB1RSTR1_I2C1RST;__DSB();
    RCC->APB1RSTR1&=~RCC_APB1RSTR1_I2C1RST;__DSB();
    GPIOB->OTYPER|=(1u<<6)|(1u<<7);
    GPIOB->PUPDR&=~(15u<<12);
    GPIOB->OSPEEDR=(GPIOB->OSPEEDR&~(15u<<12))|(5u<<12);
    GPIOB->AFR[0]=(GPIOB->AFR[0]&~0xff000000u)|0x44000000u;
    GPIOB->MODER=(GPIOB->MODER&~(15u<<12))|(10u<<12);
    I2C1->CR1=0;I2C1->TIMINGR=HY_I2C_TIMING;
    I2C1->CR1=I2C_CR1_PE; /* analog filter ON, digital filter0 */
    if(I2C1->TIMINGR!=HY_I2C_TIMING||I2C1->CR1!=I2C_CR1_PE) {
        emergency(0);return AIC_IO;
    }
    const hy_i2c_io io={0,read_reg,write_reg,now_ms,alive,emergency};
    if(!hy_i2c_bind(&hy_codec_bus,&io,100000,10)){emergency(0);return AIC_IO;}
    const aic_hal hal={0,write_codec,read_codec,sleep_ms,reset_codec,now_ms};
    aic_result result=aic3206_bind(&hy_codec,&hal);
    if(result!=AIC_OK)return result;
    sleep_ms(0,5); /* elapsed allowance, not measurement of rail settling */
    if(!alive(0))return AIC_IO;
    return aic3206_start(&hy_codec,44100);
}

uint32_t hy_target_now_ms(void) {return now_ms(0);}
bool hy_target_delay_ms(uint32_t ms) {sleep_ms(0,ms);return alive(0);}
bool hy_target_alive(void) {return alive(0);}
