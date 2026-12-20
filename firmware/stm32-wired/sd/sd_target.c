/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "sd_target.h"
#include "codec_target.h"
#include "../clock_contract.h"
sd_card hy_sd_card;
volatile uint32_t hy_sd_result,hy_sd_spi_error,hy_sd_actual_hz;
uint8_t hy_sd_sector[512];
static bool configured;
static uint32_t previous_cycle,stalled_cycle_reads;
static bool present(void *ctx) {(void)ctx;return !(GPIOC->IDR&(1u<<4));}
static void select_card(void *ctx,bool selected) {(void)ctx;GPIOA->BSRR=1u<<(selected?20:4);}
static void fail(uint32_t error) {
    select_card(0,false);configured=false;hy_sd_actual_hz=0;hy_sd_spi_error=error;
    SPI1->CR1&=~SPI_CR1_SPE;
    RCC->APB2RSTR|=RCC_APB2RSTR_SPI1RST;__DSB();
    RCC->APB2RSTR&=~RCC_APB2RSTR_SPI1RST;__DSB();
}
static bool rate(void *ctx,uint32_t requested) {
    (void)ctx;
    if(requested<100000||requested>12000000||!hy_target_alive()){fail(7);return false;}
    if(configured&&(SPI1->SR&(SPI_SR_BSY|SPI_SR_RXNE|SPI_SR_FTLVL|SPI_SR_FRLVL))) {fail(5);return false;}
    unsigned br=0;uint32_t divisor=2;
    while(STM32_WIRED_SYSCLK_HZ/divisor>requested&&br<7){br++;divisor*=2;}
    if(STM32_WIRED_SYSCLK_HZ/divisor>requested){fail(7);return false;}
    select_card(0,false);
    SPI1->CR1=0;
    SPI1->CR2=(7u<<SPI_CR2_DS_Pos)|SPI_CR2_FRXTH;
    uint32_t control=SPI_CR1_MSTR|SPI_CR1_SSM|SPI_CR1_SSI|(br<<SPI_CR1_BR_Pos)|SPI_CR1_SPE;
    SPI1->CR1=control;__DSB();
    if(SPI1->CR1!=control||SPI1->CR2!=((7u<<SPI_CR2_DS_Pos)|SPI_CR2_FRXTH)) {fail(8);return false;}
    previous_cycle=DWT->CYCCNT;stalled_cycle_reads=0;
    hy_sd_actual_hz=STM32_WIRED_SYSCLK_HZ/divisor;configured=true;hy_sd_spi_error=0;return true;
}
static bool wait_flag(uint32_t mask,bool set,uint32_t start,uint32_t timeout,uint32_t *budget) {
    while(*budget) {
        --*budget;
        if(!present(0)){fail(2);return false;}
        if(!hy_target_alive()){fail(6);return false;}
        /* Persists across short successful transfers: a stopped CYCCNT must
         * also terminate higher-level token polling with otherwise-ready SPI. */
        uint32_t cycle=DWT->CYCCNT;
        if(cycle==previous_cycle) {if(++stalled_cycle_reads>=1024){fail(3);return false;}}
        else {previous_cycle=cycle;stalled_cycle_reads=0;}
        uint32_t status=SPI1->SR;
        if(status&(SPI_SR_OVR|SPI_SR_MODF|SPI_SR_FRE)){fail(4);return false;}
        if((uint32_t)(hy_target_now_ms()-start)>=timeout){fail(3);return false;}
        if((status&mask)==(set?mask:0u))return true;
    }
    fail(3);return false; /* independent bound if CYCCNT stalls */
}
static bool exchange(void *ctx,const uint8_t *tx,uint8_t *rx,size_t n,uint32_t timeout) {
    (void)ctx;
    if(!configured||!timeout||timeout>50||n>512)return false;
    uint32_t start=hy_target_now_ms(),budget=100000;
    if(SPI1->SR&(SPI_SR_RXNE|SPI_SR_FRLVL)){fail(5);return false;}
    for(size_t i=0;i<n;i++) {
        if(!wait_flag(SPI_SR_TXE,true,start,timeout,&budget))return false;
        /* DR must be accessed as bytes with DS=8, avoiding 16-bit packing. */
        *(volatile uint8_t *)&SPI1->DR=tx?tx[i]:0xff;
        if(!wait_flag(SPI_SR_RXNE,true,start,timeout,&budget))return false;
        uint8_t value=*(volatile uint8_t *)&SPI1->DR;
        if(rx)rx[i]=value;
    }
    if(!wait_flag(SPI_SR_FTLVL,false,start,timeout,&budget))return false;
    if(!wait_flag(SPI_SR_BSY,false,start,timeout,&budget))return false;
    return wait_flag(SPI_SR_FRLVL,false,start,timeout,&budget);
}
static uint32_t now(void *ctx){(void)ctx;return hy_target_now_ms();}
static void sleep_card(void *ctx,uint32_t ms){(void)ctx;(void)hy_target_delay_ms(ms);}
sd_result hy_sd_bind(void) {
    select_card(0,false);configured=false;hy_sd_actual_hz=0;hy_sd_spi_error=0;
    RCC->APB2ENR|=RCC_APB2ENR_SPI1EN;(void)RCC->APB2ENR;__DSB();
    RCC->APB2RSTR|=RCC_APB2RSTR_SPI1RST;__DSB();
    RCC->APB2RSTR&=~RCC_APB2RSTR_SPI1RST;__DSB();
    GPIOA->OTYPER&=~(7u<<5);GPIOA->PUPDR&=~(63u<<10);
    GPIOA->OSPEEDR=(GPIOA->OSPEEDR&~(63u<<10))|(42u<<10);
    GPIOA->AFR[0]=(GPIOA->AFR[0]&~0xfff00000u)|0x55500000u;
    GPIOA->MODER=(GPIOA->MODER&~(63u<<10))|(42u<<10);
    GPIOC->MODER&=~(3u<<8);GPIOC->PUPDR&=~(3u<<8);
    if(!rate(0,400000))return SD_IO;
    const sd_hal hal={0,exchange,select_card,rate,present,now,sleep_card};
    return sd_card_bind(&hy_sd_card,&hal);
}
