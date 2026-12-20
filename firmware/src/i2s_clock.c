/* SPDX-License-Identifier: BSD-3-Clause */
#include "i2s_clock.h"
#include "aic3206.h"
#include "audio_i2s_64slot.pio.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "pico/stdlib.h"
#include <string.h>
/* DMA must not fetch silence from XIP flash during future flash operations. */
static uint32_t zero_word __attribute__((section(".data")))=0;
bool i2s_zero_clock_start(i2s_zero_clock *out,PIO pio,unsigned sm,unsigned data,
                         unsigned bclk,uint32_t fs) {
    aic_clock_plan plan;
    if(!out||out->running||sm>=4||data>29||bclk>28||data==bclk||data==bclk+1||
       !aic3206_plan(fs,&plan))return false;
    /* 128 BCLK/frame * 2 PIO cycles/BCLK = 256 instructions/frame.
     * PIO divider uses 8 fractional bits, so actual fs=sys_hz/divider_256. */
    uint32_t sys=clock_get_hz(clk_sys);
    uint32_t div=(sys+fs/2)/fs;
    if(div<256||div>0xffffff)return false;
    int64_t diff=(int64_t)sys-(int64_t)fs*div;
    int32_t ppm=(int32_t)(diff*1000000/((int64_t)fs*div));
    if(ppm < -70||ppm>70)return false;
    if(pio_sm_is_claimed(pio,sm)||!pio_can_add_program(pio,&audio_i2s_64slot_program))return false;
    int dma=dma_claim_unused_channel(false);if(dma<0)return false;
    unsigned offset=pio_add_program(pio,&audio_i2s_64slot_program);pio_sm_claim(pio,sm);
    *out=(i2s_zero_clock){.pio=pio,.sm=sm,.offset=offset,.data_pin=data,.clock_base=bclk,
        .dma_channel=dma,.divider_256=div,.nominal_error_ppm=ppm};
    pio_sm_config c=audio_i2s_64slot_program_get_default_config(offset);
    sm_config_set_out_pins(&c,data,1);sm_config_set_sideset_pins(&c,bclk);
    sm_config_set_out_shift(&c,false,true,32);sm_config_set_fifo_join(&c,PIO_FIFO_JOIN_TX);
    sm_config_set_clkdiv_int_frac8(&c,div>>8,div&255);
    pio_sm_init(pio,sm,offset,&c);
    pio_gpio_init(pio,data);pio_gpio_init(pio,bclk);pio_gpio_init(pio,bclk+1);
    uint32_t pins=(1u<<data)|(3u<<bclk);
    pio_sm_set_pins_with_mask(pio,sm,0,pins);pio_sm_set_pindirs_with_mask(pio,sm,pins,pins);
    /* Load loop length without SET's five-bit immediate limit. */
    pio_sm_put(pio,sm,62);pio_sm_exec(pio,sm,pio_encode_pull(false,true));
    pio_sm_exec(pio,sm,pio_encode_mov(pio_y,pio_osr));
    pio_sm_exec(pio,sm,pio_encode_mov(pio_osr,pio_null));
    for(unsigned i=0;i<8;i++)pio_sm_put(pio,sm,0);
    pio_sm_exec(pio,sm,pio_encode_jmp(offset+audio_i2s_64slot_offset_entry_point));
    dma_channel_config dc=dma_channel_get_default_config(dma);
    channel_config_set_transfer_data_size(&dc,DMA_SIZE_32);
    channel_config_set_read_increment(&dc,false);channel_config_set_write_increment(&dc,false);
    channel_config_set_dreq(&dc,pio_get_dreq(pio,sm,true));
    dma_channel_configure(dma,&dc,&pio->txf[sm],&zero_word,dma_encode_endless_transfer_count(),true);
    pio_sm_set_enabled(pio,sm,true);out->running=true;return true;
}
void i2s_zero_clock_stop(i2s_zero_clock *c) {
    if(!c||!c->running)return;
    pio_sm_set_enabled(c->pio,c->sm,false);dma_channel_abort(c->dma_channel);
    dma_channel_unclaim(c->dma_channel);pio_sm_clear_fifos(c->pio,c->sm);
    pio_sm_unclaim(c->pio,c->sm);pio_remove_program(c->pio,&audio_i2s_64slot_program,c->offset);
    unsigned pins[]={c->data_pin,c->clock_base,c->clock_base+1};
    for(unsigned i=0;i<3;i++){gpio_init(pins[i]);gpio_put(pins[i],false);gpio_set_dir(pins[i],GPIO_OUT);}
    c->running=false;
}
