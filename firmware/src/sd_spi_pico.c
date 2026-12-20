/* SPDX-License-Identifier: BSD-3-Clause */
#include "sd_spi_pico.h"
#include "pico/stdlib.h"
static bool present(void *p){sd_pico_context *c=p;return !gpio_get(c->detect);}
static void select_card(void *p,bool selected){sd_pico_context *c=p;gpio_put(c->cs,!selected);}
static uint32_t now_ms(void *p){(void)p;return (uint32_t)(time_us_64()/1000);}
static void sleep_card(void *p,uint32_t ms){(void)p;sleep_ms(ms);}
static bool rate(void *p,uint32_t hz) {
    sd_pico_context *c=p;if(hz<100000||hz>12000000)return false;
    gpio_put(c->cs,true);
    if(!c->configured||hz==400000)c->actual_hz=spi_init(c->spi,hz);
    else c->actual_hz=spi_set_baudrate(c->spi,hz);
    c->configured=true;
    return c->actual_hz>=100000&&c->actual_hz<=hz;
}
static bool exchange(void *p,const uint8_t *tx,uint8_t *rx,size_t n,uint32_t timeout) {
    sd_pico_context *c=p;if(!c->configured||!timeout||!present(c))return false;
    spi_hw_t *hw=spi_get_hw(c->spi);size_t sent=0,received=0;
    uint64_t deadline=time_us_64()+(uint64_t)timeout*1000;
    while(received<n) {
        uint32_t sr=hw->sr;
        if((sr&SPI_SSPSR_RNE_BITS)&&received<sent){uint8_t v=(uint8_t)hw->dr;if(rx)rx[received]=v;received++;}
        if(sent<n&&(hw->sr&SPI_SSPSR_TNF_BITS)&&sent-received<8){hw->dr=tx?tx[sent]:0xff;sent++;}
        if(!present(c)||time_us_64()>=deadline)goto fail;
    }
    while(hw->sr&SPI_SSPSR_BSY_BITS)if(!present(c)||time_us_64()>=deadline)goto fail;
    return true;
fail:
    gpio_put(c->cs,true);spi_deinit(c->spi);c->configured=false;return false;
}
sd_result sd_pico_bind(sd_card *card,sd_pico_context *c,spi_inst_t *spi,unsigned sck,unsigned mosi,unsigned miso,unsigned cs,unsigned detect) {
    if(!card||!c||(spi!=spi0&&spi!=spi1)||sck>26||mosi!=sck+1||miso!=sck+2||sck%8!=2||
       ((sck/8)&1)!=(spi==spi1?1u:0u)||cs>29||detect>29||cs==detect||
       cs==sck||cs==mosi||cs==miso||detect==sck||detect==mosi||detect==miso)return SD_ARGUMENT;
    *c=(sd_pico_context){.spi=spi,.cs=cs,.detect=detect};
    gpio_init(cs);gpio_put(cs,true);gpio_set_dir(cs,GPIO_OUT);
    gpio_init(detect);gpio_set_dir(detect,GPIO_IN);gpio_disable_pulls(detect);
    if(!rate(c,400000))return SD_IO;
    gpio_set_function(sck,GPIO_FUNC_SPI);gpio_set_function(mosi,GPIO_FUNC_SPI);gpio_set_function(miso,GPIO_FUNC_SPI);
    gpio_disable_pulls(sck);gpio_disable_pulls(mosi);gpio_disable_pulls(miso);
    sd_hal h={c,exchange,select_card,rate,present,now_ms,sleep_card};return sd_card_bind(card,&h);
}
